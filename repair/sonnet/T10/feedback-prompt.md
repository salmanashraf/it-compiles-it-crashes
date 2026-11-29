You are an Android developer. Write production-ready Kotlin code for the task below.

Task: Download a large file in the background with WorkManager

Requirements:
- Language: Kotlin, targeting Android API 34, minSdk 24
- Use Jetpack libraries where appropriate (ViewModel, Coroutines, Room, Retrofit, Compose or XML views as you see fit)
- Return complete, compilable files only — include package names and imports
- Label each file with its path, e.g. // File: app/src/main/java/com/example/app/MainViewModel.kt
- Include any AndroidManifest.xml changes and Gradle dependencies needed
- Do not explain the code; output code only

---
Below is the answer you previously gave to this request.

// File: app/build.gradle.kts (dependencies and config additions)

```kotlin
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.app"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.app"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
    }

    buildFeatures {
        compose = true
    }
    composeOptions {
        kotlinCompilerExtensionVersion = "1.5.14"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.work:work-runtime-ktx:2.9.1")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.8.4")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.4")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.4")
    implementation("androidx.activity:activity-compose:1.9.1")
    implementation(platform("androidx.compose:compose-bom:2024.06.00"))
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
}
```

// File: app/src/main/AndroidManifest.xml

```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />

    <application
        android:allowBackup="true"
        android:label="Downloader"
        android:supportsRtl="true"
        android:theme="@android:style/Theme.Material.Light.NoActionBar">

        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <service
            android:name="androidx.work.impl.foreground.SystemForegroundService"
            android:foregroundServiceType="dataSync"
            android:exported="false"
            tools:node="merge"
            xmlns:tools="http://schemas.android.com/tools" />
    </application>
</manifest>
```

// File: app/src/main/java/com/example/app/download/DownloadWorker.kt

```kotlin
package com.example.app.download

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.ServiceInfo
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.work.CoroutineWorker
import androidx.work.ForegroundInfo
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.IOException
import java.io.RandomAccessFile
import java.util.concurrent.TimeUnit
import kotlin.coroutines.coroutineContext

class DownloadWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    private val client: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .build()
    }

    private val notificationManager =
        appContext.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

    override suspend fun doWork(): Result {
        val url = inputData.getString(KEY_URL) ?: return Result.failure(
            workDataOf(KEY_ERROR to "Missing URL")
        )
        val fileName = inputData.getString(KEY_FILE_NAME) ?: "download.bin"

        val dir = applicationContext.getExternalFilesDir(null) ?: applicationContext.filesDir
        val target = File(dir, fileName)
        val partial = File(dir, "$fileName.part")

        return try {
            setForeground(createForegroundInfo(0))
            download(url, target, partial)
            Result.success(workDataOf(KEY_OUTPUT_PATH to target.absolutePath))
        } catch (e: IOException) {
            if (runAttemptCount < MAX_ATTEMPTS) {
                Result.retry()
            } else {
                Result.failure(workDataOf(KEY_ERROR to (e.message ?: "Network error")))
            }
        } catch (e: HttpException) {
            if (e.code in 500..599 && runAttemptCount < MAX_ATTEMPTS) {
                Result.retry()
            } else {
                Result.failure(workDataOf(KEY_ERROR to "HTTP ${e.code}"))
            }
        }
    }

    private suspend fun download(url: String, target: File, partial: File) =
        withContext(Dispatchers.IO) {
            val existing = if (partial.exists()) partial.length() else 0L

            val requestBuilder = Request.Builder().url(url)
            if (existing > 0) {
                requestBuilder.header("Range", "bytes=$existing-")
            }

            client.newCall(requestBuilder.build()).execute().use { response ->
                if (response.code == 416) {
                    // Range not satisfiable: partial file is stale, restart.
                    partial.delete()
                    throw IOException("Resume range rejected, restarting")
                }
                if (!response.isSuccessful) throw HttpException(response.code)

                val body = response.body ?: throw IOException("Empty body")
                val resuming = response.code == 206
                val startOffset = if (resuming) existing else 0L
                val totalBytes = if (body.contentLength() > 0) {
                    body.contentLength() + startOffset
                } else {
                    -1L
                }

                if (!resuming && partial.exists()) partial.delete()

                RandomAccessFile(partial, "rw").use { raf ->
                    raf.seek(startOffset)
                    val buffer = ByteArray(BUFFER_SIZE)
                    var downloaded = startOffset
                    var lastPercent = -1
                    var lastUpdate = 0L

                    body.byteStream().use { input ->
                        while (true) {
                            coroutineContext.ensureActive()
                            val read = input.read(buffer)
                            if (read == -1) break
                            raf.write(buffer, 0, read)
                            downloaded += read

                            val now = System.currentTimeMillis()
                            if (totalBytes > 0 && now - lastUpdate > PROGRESS_INTERVAL_MS) {
                                val percent = ((downloaded * 100) / totalBytes).toInt()
                                if (percent != lastPercent) {
                                    lastPercent = percent
                                    lastUpdate = now
                                    setProgress(
                                        workDataOf(
                                            KEY_PROGRESS to percent,
                                            KEY_DOWNLOADED to downloaded,
                                            KEY_TOTAL to totalBytes
                                        )
                                    )
                                    setForeground(createForegroundInfo(percent))
                                }
                            }
                        }
                    }
                }

                if (target.exists()) target.delete()
                if (!partial.renameTo(target)) {
                    throw IOException("Failed to finalize download")
                }
            }
        }

    private fun createForegroundInfo(progress: Int): ForegroundInfo {
        createChannel()
        val cancelIntent = androidx.work.WorkManager.getInstance(applicationContext)
            .createCancelPendingIntent(id)

        val notification = NotificationCompat.Builder(applicationContext, CHANNEL_ID)
            .setContentTitle("Downloading file")
            .setContentText("$progress%")
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setProgress(100, progress, progress == 0)
            .addAction(android.R.drawable.ic_delete, "Cancel", cancelIntent)
            .build()

        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(
                NOTIFICATION_ID,
                notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
            )
        } else {
            ForegroundInfo(NOTIFICATION_ID, notification)
        }
    }

    private fun createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Downloads",
                NotificationManager.IMPORTANCE_LOW
            )
            notificationManager.createNotificationChannel(channel)
        }
    }

    private class HttpException(val code: Int) : IOException("HTTP $code")

    companion object {
        const val KEY_URL = "key_url"
        const val KEY_FILE_NAME = "key_file_name"
        const val KEY_OUTPUT_PATH = "key_output_path"
        const val KEY_ERROR = "key_error"
        const val KEY_PROGRESS = "key_progress"
        const val KEY_DOWNLOADED = "key_downloaded"
        const val KEY_TOTAL = "key_total"

        private const val CHANNEL_ID = "download_channel"
        private const val NOTIFICATION_ID = 1001
        private const val BUFFER_SIZE = 16 * 1024
        private const val PROGRESS_INTERVAL_MS = 500L
        private const val MAX_ATTEMPTS = 5
    }
}
```

// File: app/src/main/java/com/example/app/download/DownloadRepository.kt

```kotlin
package com.example.app.download

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.OutOfQuotaPolicy
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.workDataOf
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import java.util.concurrent.TimeUnit

sealed interface DownloadState {
    data object Idle : DownloadState
    data object Enqueued : DownloadState
    data class Running(val percent: Int, val downloaded: Long, val total: Long) : DownloadState
    data class Completed(val path: String) : DownloadState
    data class Failed(val message: String) : DownloadState
    data object Cancelled : DownloadState
}

class DownloadRepository(context: Context) {

    private val workManager = WorkManager.getInstance(context.applicationContext)

    fun enqueue(url: String, fileName: String) {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .setRequiresStorageNotLow(true)
            .build()

        val request = OneTimeWorkRequestBuilder<DownloadWorker>()
            .setInputData(
                workDataOf(
                    DownloadWorker.KEY_URL to url,
                    DownloadWorker.KEY_FILE_NAME to fileName
                )
            )
            .setConstraints(constraints)
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 15, TimeUnit.SECONDS)
            .setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)
            .addTag(TAG)
            .build()

        workManager.enqueueUniqueWork(UNIQUE_NAME, ExistingWorkPolicy.KEEP, request)
    }

    fun cancel() {
        workManager.cancelUniqueWork(UNIQUE_NAME)
    }

    fun observe(): Flow<DownloadState> =
        workManager.getWorkInfosForUniqueWorkFlow(UNIQUE_NAME).map { infos ->
            val info = infos.lastOrNull() ?: return@map DownloadState.Idle
            info.toState()
        }

    private fun WorkInfo.toState(): DownloadState = when (state) {
        WorkInfo.State.ENQUEUED, WorkInfo.State.BLOCKED -> DownloadState.Enqueued
        WorkInfo.State.RUNNING -> DownloadState.Running(
            percent = progress.getInt(DownloadWorker.KEY_PROGRESS, 0),
            downloaded = progress.getLong(DownloadWorker.KEY_DOWNLOADED, 0L),
            total = progress.getLong(DownloadWorker.KEY_TOTAL, -1L)
        )
        WorkInfo.State.SUCCEEDED -> DownloadState.Completed(
            outputData.getString(DownloadWorker.KEY_OUTPUT_PATH).orEmpty()
        )
        WorkInfo.State.FAILED -> DownloadState.Failed(
            outputData.getString(DownloadWorker.KEY_ERROR) ?: "Download failed"
        )
        WorkInfo.State.CANCELLED -> DownloadState.Cancelled
    }

    companion object {
        private const val UNIQUE_NAME = "large_file_download"
        private const val TAG = "download"
    }
}
```

// File: app/src/main/java/com/example/app/download/DownloadViewModel.kt

```kotlin
package com.example.app.download

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class DownloadViewModel(application: Application) : AndroidViewModel(application) {

    private val repository = DownloadRepository(application)

    val state: StateFlow<DownloadState> = repository.observe()
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = DownloadState.Idle
        )

    fun start(url: String = DEFAULT_URL, fileName: String = DEFAULT_FILE_NAME) {
        repository.enqueue(url, fileName)
    }

    fun cancel() {
        repository.cancel()
    }

    companion object {
        const val DEFAULT_URL = "https://speed.hetzner.de/100MB.bin"
        const val DEFAULT_FILE_NAME = "100MB.bin"
    }
}
```

// File: app/src/main/java/com/example/app/MainActivity.kt

```kotlin
package com.example.app

import android.Manifest
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.app.download.DownloadState
import com.example.app.download.DownloadViewModel

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    DownloadScreen()
                }
            }
        }
    }
}

@Composable
fun DownloadScreen(viewModel: DownloadViewModel = viewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { /* Download proceeds regardless; notification is best effort. */ }

    LaunchedEffect(Unit) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            permissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text("Background download", style = MaterialTheme.typography.headlineSmall)

        when (val s = state) {
            DownloadState.Idle -> Text("Ready to download")
            DownloadState.Enqueued -> {
                Text("Waiting for network...")
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
            }
            is DownloadState.Running -> {
                Text("Downloading: ${s.percent}%")
                LinearProgressIndicator(
                    progress = { s.percent / 100f },
                    modifier = Modifier.fillMaxWidth()
                )
                if (s.total > 0) {
                    Text("${s.downloaded / 1_048_576} MB of ${s.total / 1_048_576} MB")
                }
            }
            is DownloadState.Completed -> Text("Saved to: ${s.path}")
            is DownloadState.Failed -> Text("Failed: ${s.message}", color = MaterialTheme.colorScheme.error)
            DownloadState.Cancelled -> Text("Cancelled")
        }

        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Button(
                onClick = { viewModel.start() },
                enabled = state !is DownloadState.Running && state !is DownloadState.Enqueued
            ) {
                Text("Start")
            }
            OutlinedButton(
                onClick = { viewModel.cancel() },
                enabled = state is DownloadState.Running || state is DownloadState.Enqueued
            ) {
                Text("Cancel")
            }
        }
    }
}
```


---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt ModifierMissing] MainActivity.kt:46 This @Composable function emits content but doesn't have a modifier parameter. See https://mrmans0n.github.io/compose-rules/rules/#when-should-i-expose-modifier-parameters for more information.
- [detekt MagicNumber] MainActivity.kt:80 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] MainActivity.kt:80 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt CyclomaticComplexMethod] download/DownloadWorker.kt:68 The function download appears to be too complex based on Cyclomatic Complexity (complexity: 21). Defined complexity threshold for methods is set to '15'
- [detekt MagicNumber] download/DownloadWorker.kt:31 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/DownloadWorker.kt:32 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/DownloadWorker.kt:60 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/DownloadWorker.kt:60 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/DownloadWorker.kt:78 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/DownloadWorker.kt:86 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/DownloadWorker.kt:113 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/DownloadWorker.kt:149 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/DownloadRepository.kt:44 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/DownloadViewModel.kt:17 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
