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

```kotlin
// File: build.gradle.kts
plugins {
    id("com.android.application") version "8.7.2" apply false
    id("org.jetbrains.kotlin.android") version "2.0.21" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.0.21" apply false
}
```

```kotlin
// File: app/build.gradle.kts
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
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
}

kotlin {
    jvmToolchain(17)
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.3")

    implementation(platform("androidx.compose:compose-bom:2024.10.01"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")

    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-livedata-ktx:2.8.7")

    implementation("androidx.work:work-runtime-ktx:2.10.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
}
```

```xml
<!-- File: app/src/main/AndroidManifest.xml -->
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />

    <application
        android:allowBackup="true"
        android:label="Large File Downloader"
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
            tools:node="merge" />

    </application>
</manifest>
```

```kotlin
// File: app/src/main/java/com/example/app/download/LargeFileDownloadWorker.kt
package com.example.app.download

import android.content.Context
import android.content.pm.ServiceInfo
import android.os.Build
import androidx.core.app.NotificationChannelCompat
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.work.CoroutineWorker
import androidx.work.ForegroundInfo
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.io.InputStream
import java.util.concurrent.TimeUnit

class LargeFileDownloadWorker(
    appContext: Context,
    params: WorkerParameters,
) : CoroutineWorker(appContext, params) {

    override suspend fun getForegroundInfo(): ForegroundInfo =
        createForegroundInfo(progress = 0, text = "Preparing download")

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val url = inputData.getString(KEY_URL)
        val rawName = inputData.getString(KEY_FILE_NAME)
        if (url.isNullOrBlank() || rawName.isNullOrBlank()) {
            return@withContext Result.failure(errorData("Missing url or file name"))
        }

        val fileName = File(rawName).name
        promoteToForeground(0, "Starting download")

        val dir = File(applicationContext.filesDir, DOWNLOAD_DIR).apply { mkdirs() }
        val target = File(dir, fileName)
        val partial = File(dir, "$fileName.part")

        try {
            val resumeFrom = if (partial.exists()) partial.length() else 0L
            val request = Request.Builder()
                .url(url)
                .apply { if (resumeFrom > 0) header("Range", "bytes=$resumeFrom-") }
                .build()

            httpClient.newCall(request).execute().use { response ->
                when {
                    response.code == HTTP_RANGE_NOT_SATISFIABLE -> {
                        partial.delete()
                        return@withContext Result.retry()
                    }
                    response.code == HTTP_TOO_MANY_REQUESTS || response.code >= 500 ->
                        return@withContext Result.retry()
                    !response.isSuccessful ->
                        return@withContext Result.failure(errorData("HTTP ${response.code}"))
                }

                val body = response.body
                    ?: return@withContext Result.failure(errorData("Empty response body"))

                val append = response.code == HTTP_PARTIAL_CONTENT && resumeFrom > 0
                if (!append) partial.delete()
                val base = if (append) resumeFrom else 0L
                val remote = body.contentLength()
                val total = if (remote >= 0) base + remote else -1L

                body.byteStream().use { input ->
                    FileOutputStream(partial, append).use { output ->
                        copyWithProgress(input, output, base, total)
                        output.fd.sync()
                    }
                }
            }

            if (target.exists()) target.delete()
            if (!partial.renameTo(target)) {
                return@withContext Result.failure(errorData("Could not move download into place"))
            }
            Result.success(workDataOf(KEY_FILE_PATH to target.absolutePath))
        } catch (e: IOException) {
            if (runAttemptCount < MAX_ATTEMPTS) {
                Result.retry()
            } else {
                Result.failure(errorData(e.message ?: "Network or storage error"))
            }
        }
    }

    private suspend fun copyWithProgress(
        input: InputStream,
        output: FileOutputStream,
        start: Long,
        total: Long,
    ) {
        val buffer = ByteArray(BUFFER_SIZE)
        var written = start
        var lastPercent = -1
        while (true) {
            currentCoroutineContext().ensureActive()
            val read = input.read(buffer)
            if (read == -1) break
            output.write(buffer, 0, read)
            written += read

            if (total > 0) {
                val percent = ((written * 100) / total).toInt()
                if (percent != lastPercent) {
                    lastPercent = percent
                    setProgress(
                        workDataOf(
                            KEY_PROGRESS to percent,
                            KEY_BYTES_DOWNLOADED to written,
                            KEY_TOTAL_BYTES to total,
                        )
                    )
                    promoteToForeground(percent, "$percent% downloaded")
                }
            }
        }
    }

    private suspend fun promoteToForeground(progress: Int, text: String) {
        try {
            setForeground(createForegroundInfo(progress, text))
        } catch (e: IllegalStateException) {
            // The platform refused a foreground start; continue as background work.
        }
    }

    private fun createForegroundInfo(progress: Int, text: String): ForegroundInfo {
        val context = applicationContext
        ensureChannel(context)

        val cancelIntent = WorkManager.getInstance(context).createCancelPendingIntent(id)
        val notification = NotificationCompat.Builder(context, CHANNEL_ID)
            .setContentTitle("Downloading file")
            .setContentText(text)
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setProgress(100, progress, progress == 0)
            .addAction(android.R.drawable.ic_menu_close_clear_cancel, "Cancel", cancelIntent)
            .build()

        val notificationId = id.hashCode()
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(notificationId, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            ForegroundInfo(notificationId, notification)
        }
    }

    private fun ensureChannel(context: Context) {
        val channel = NotificationChannelCompat.Builder(CHANNEL_ID, NotificationManagerCompat.IMPORTANCE_LOW)
            .setName("File downloads")
            .build()
        NotificationManagerCompat.from(context).createNotificationChannel(channel)
    }

    private fun errorData(message: String) = workDataOf(KEY_ERROR to message)

    companion object {
        const val KEY_URL = "url"
        const val KEY_FILE_NAME = "file_name"
        const val KEY_PROGRESS = "progress"
        const val KEY_BYTES_DOWNLOADED = "bytes_downloaded"
        const val KEY_TOTAL_BYTES = "total_bytes"
        const val KEY_FILE_PATH = "file_path"
        const val KEY_ERROR = "error"

        private const val CHANNEL_ID = "large_file_downloads"
        private const val DOWNLOAD_DIR = "downloads"
        private const val BUFFER_SIZE = 64 * 1024
        private const val MAX_ATTEMPTS = 5
        private const val HTTP_PARTIAL_CONTENT = 206
        private const val HTTP_RANGE_NOT_SATISFIABLE = 416
        private const val HTTP_TOO_MANY_REQUESTS = 429

        private val httpClient: OkHttpClient by lazy {
            OkHttpClient.Builder()
                .connectTimeout(30, TimeUnit.SECONDS)
                .readTimeout(60, TimeUnit.SECONDS)
                .retryOnConnectionFailure(true)
                .build()
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/download/DownloadScheduler.kt
package com.example.app.download

import android.content.Context
import androidx.lifecycle.asFlow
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
import java.util.UUID
import java.util.concurrent.TimeUnit

object DownloadScheduler {

    fun enqueue(
        context: Context,
        url: String,
        fileName: String,
        wifiOnly: Boolean = true,
    ): UUID {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(if (wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED)
            .setRequiresStorageNotLow(true)
            .build()

        val request = OneTimeWorkRequestBuilder<LargeFileDownloadWorker>()
            .setInputData(
                workDataOf(
                    LargeFileDownloadWorker.KEY_URL to url,
                    LargeFileDownloadWorker.KEY_FILE_NAME to fileName,
                )
            )
            .setConstraints(constraints)
            .setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
            .build()

        WorkManager.getInstance(context).enqueueUniqueWork(
            uniqueName(fileName),
            ExistingWorkPolicy.KEEP,
            request,
        )
        return request.id
    }

    fun observe(context: Context, fileName: String): Flow<WorkInfo?> =
        WorkManager.getInstance(context)
            .getWorkInfosForUniqueWorkLiveData(uniqueName(fileName))
            .asFlow()
            .map { infos -> infos.firstOrNull() }

    fun cancel(context: Context, fileName: String) {
        WorkManager.getInstance(context).cancelUniqueWork(uniqueName(fileName))
    }

    private fun uniqueName(fileName: String) = "download:$fileName"
}
```

```kotlin
// File: app/src/main/java/com/example/app/DownloadViewModel.kt
package com.example.app

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import androidx.work.WorkInfo
import com.example.app.download.DownloadScheduler
import com.example.app.download.LargeFileDownloadWorker
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

data class DownloadUiState(
    val state: WorkInfo.State? = null,
    val progress: Int = 0,
    val filePath: String? = null,
    val error: String? = null,
) {
    val isBusy: Boolean
        get() = state == WorkInfo.State.ENQUEUED ||
            state == WorkInfo.State.RUNNING ||
            state == WorkInfo.State.BLOCKED
}

class DownloadViewModel(application: Application) : AndroidViewModel(application) {

    private val fileName = "large-file.bin"

    val uiState: StateFlow<DownloadUiState> =
        DownloadScheduler.observe(application, fileName)
            .map { it.toUiState() }
            .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), DownloadUiState())

    fun startDownload(url: String) {
        DownloadScheduler.enqueue(getApplication(), url, fileName)
    }

    fun cancelDownload() {
        DownloadScheduler.cancel(getApplication(), fileName)
    }

    private fun WorkInfo?.toUiState(): DownloadUiState {
        if (this == null) return DownloadUiState()
        return DownloadUiState(
            state = this.state,
            progress = progress.getInt(LargeFileDownloadWorker.KEY_PROGRESS, 0),
            filePath = outputData.getString(LargeFileDownloadWorker.KEY_FILE_PATH),
            error = outputData.getString(LargeFileDownloadWorker.KEY_ERROR),
        )
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/MainActivity.kt
package com.example.app

import android.Manifest
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.ui.Modifier

class MainActivity : ComponentActivity() {

    private val requestNotifications =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            requestNotifications.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    DownloadScreen()
                }
            }
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/DownloadScreen.kt
package com.example.app

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.work.WorkInfo

private const val SAMPLE_URL = "https://example.com/large-file.bin"

@Composable
fun DownloadScreen(viewModel: DownloadViewModel = viewModel()) {
    val ui by viewModel.uiState.collectAsState()
    var url by rememberSaveable { mutableStateOf(SAMPLE_URL) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        OutlinedTextField(
            value = url,
            onValueChange = { url = it },
            label = { Text("File URL") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )

        Button(
            onClick = { viewModel.startDownload(url.trim()) },
            enabled = !ui.isBusy && url.isNotBlank(),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text("Download in background")
        }

        if (ui.isBusy) {
            LinearProgressIndicator(
                progress = { ui.progress / 100f },
                modifier = Modifier.fillMaxWidth(),
            )
            Text("${ui.progress}%")
            OutlinedButton(
                onClick = viewModel::cancelDownload,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text("Cancel")
            }
        }

        when (ui.state) {
            WorkInfo.State.SUCCEEDED -> Text("Saved to ${ui.filePath}")
            WorkInfo.State.FAILED -> Text("Failed: ${ui.error ?: "unknown error"}")
            WorkInfo.State.CANCELLED -> Text("Cancelled")
            else -> Unit
        }
    }
}
```


---
The project did not compile. First compiler errors:
- e: projects/haiku/T10/s1/app/src/main/java/com/example/app/MainActivity.kt:25:45 Unresolved reference 'fillMaxSize'.

Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt ModifierMissing] DownloadScreen.kt:27 This @Composable function emits content but doesn't have a modifier parameter. See https://mrmans0n.github.io/compose-rules/rules/#when-should-i-expose-modifier-parameters for more information.
- [detekt CyclomaticComplexMethod] download/LargeFileDownloadWorker.kt:34 The function doWork appears to be too complex based on Cyclomatic Complexity (complexity: 24). Defined complexity threshold for methods is set to '15'
- [detekt SwallowedException] download/LargeFileDownloadWorker.kt:134 The caught exception is swallowed. The original exception could be lost.
- [detekt MagicNumber] download/LargeFileDownloadWorker.kt:61 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/LargeFileDownloadWorker.kt:115 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/LargeFileDownloadWorker.kt:150 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] download/DownloadScheduler.kt:41 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] DownloadViewModel.kt:33 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
