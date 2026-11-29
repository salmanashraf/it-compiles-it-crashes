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
// File: settings.gradle.kts
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "DownloadApp"
include(":app")
```

```kotlin
// File: build.gradle.kts
plugins {
    id("com.android.application") version "8.5.2" apply false
    id("org.jetbrains.kotlin.android") version "1.9.24" apply false
}
```

```kotlin
// File: app/build.gradle.kts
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

    buildTypes {
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
    }
    composeOptions {
        kotlinCompilerExtensionVersion = "1.5.14"
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.4")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.4")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.4")
    implementation(platform("androidx.compose:compose-bom:2024.06.00"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.work:work-runtime-ktx:2.9.1")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
}
```

```xml
<!-- File: app/src/main/AndroidManifest.xml -->
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />

    <application
        android:name=".DownloadApp"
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
            tools:node="merge" />
    </application>
</manifest>
```

```kotlin
// File: app/src/main/java/com/example/app/DownloadApp.kt
package com.example.app

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.os.Build

class DownloadApp : Application() {
    override fun onCreate() {
        super.onCreate()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                DownloadWorker.CHANNEL_ID,
                "Downloads",
                NotificationManager.IMPORTANCE_LOW
            ).apply { description = "Background file downloads" }
            getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/DownloadWorker.kt
package com.example.app

import android.content.Context
import android.content.pm.ServiceInfo
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.work.CoroutineWorker
import androidx.work.ForegroundInfo
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlin.coroutines.coroutineContext

class DownloadWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {

    override suspend fun getForegroundInfo(): ForegroundInfo = createForegroundInfo(0, indeterminate = true)

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val url = inputData.getString(KEY_URL) ?: return@withContext Result.failure(
            workDataOf(KEY_ERROR to "Missing URL")
        )
        val fileName = inputData.getString(KEY_FILE_NAME) ?: return@withContext Result.failure(
            workDataOf(KEY_ERROR to "Missing file name")
        )

        val dir = File(applicationContext.getExternalFilesDir(null) ?: applicationContext.filesDir, "downloads")
        if (!dir.exists() && !dir.mkdirs()) {
            return@withContext Result.failure(workDataOf(KEY_ERROR to "Cannot create directory"))
        }
        val partFile = File(dir, "$fileName.part")
        val finalFile = File(dir, fileName)

        try {
            setForeground(createForegroundInfo(0, indeterminate = true))
        } catch (e: IllegalStateException) {
            // Foreground not allowed right now (e.g. Android 12+ background restrictions); continue as regular work.
        }

        try {
            val existing = if (partFile.exists()) partFile.length() else 0L
            val requestBuilder = Request.Builder().url(url)
            if (existing > 0) requestBuilder.header("Range", "bytes=$existing-")

            client.newCall(requestBuilder.build()).execute().use { response ->
                if (!response.isSuccessful) {
                    return@withContext if (response.code in 500..599 || response.code == 408 || response.code == 429) {
                        retryOrFail("HTTP ${response.code}")
                    } else {
                        partFile.delete()
                        Result.failure(workDataOf(KEY_ERROR to "HTTP ${response.code}"))
                    }
                }
                val body = response.body ?: return@withContext retryOrFail("Empty body")

                val resumed = response.code == 206 && existing > 0
                val startOffset = if (resumed) existing else 0L
                val contentLength = body.contentLength()
                val total = if (contentLength > 0) contentLength + startOffset else -1L

                body.byteStream().use { input ->
                    FileOutputStream(partFile, resumed).use { output ->
                        val buffer = ByteArray(BUFFER_SIZE)
                        var downloaded = startOffset
                        var lastReported = -1
                        var lastReportTime = 0L
                        while (true) {
                            coroutineContext.ensureActive()
                            val read = input.read(buffer)
                            if (read == -1) break
                            output.write(buffer, 0, read)
                            downloaded += read

                            val now = System.currentTimeMillis()
                            val percent = if (total > 0) ((downloaded * 100) / total).toInt() else -1
                            if (percent != lastReported && now - lastReportTime >= PROGRESS_INTERVAL_MS) {
                                lastReported = percent
                                lastReportTime = now
                                setProgress(
                                    workDataOf(
                                        KEY_PROGRESS to percent,
                                        KEY_BYTES to downloaded,
                                        KEY_TOTAL to total
                                    )
                                )
                                updateNotification(percent)
                            }
                        }
                        output.fd.sync()
                    }
                }
            }

            if (finalFile.exists()) finalFile.delete()
            if (!partFile.renameTo(finalFile)) {
                return@withContext Result.failure(workDataOf(KEY_ERROR to "Failed to finalize file"))
            }
            Result.success(workDataOf(KEY_FILE_PATH to finalFile.absolutePath))
        } catch (e: IOException) {
            retryOrFail(e.message ?: "Network error")
        }
    }

    private fun retryOrFail(message: String): Result =
        if (runAttemptCount < MAX_RETRIES) Result.retry()
        else Result.failure(workDataOf(KEY_ERROR to message))

    private suspend fun updateNotification(percent: Int) {
        try {
            setForeground(createForegroundInfo(percent.coerceAtLeast(0), indeterminate = percent < 0))
        } catch (_: IllegalStateException) {
        }
    }

    private fun createForegroundInfo(progress: Int, indeterminate: Boolean): ForegroundInfo {
        val cancelIntent = WorkManager.getInstance(applicationContext).createCancelPendingIntent(id)
        val notification = NotificationCompat.Builder(applicationContext, CHANNEL_ID)
            .setContentTitle(inputData.getString(KEY_FILE_NAME) ?: "Downloading")
            .setContentText(if (indeterminate) "Downloading…" else "$progress%")
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setProgress(100, progress, indeterminate)
            .addAction(android.R.drawable.ic_delete, "Cancel", cancelIntent)
            .build()

        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            ForegroundInfo(NOTIFICATION_ID, notification)
        }
    }

    companion object {
        const val KEY_URL = "url"
        const val KEY_FILE_NAME = "file_name"
        const val KEY_PROGRESS = "progress"
        const val KEY_BYTES = "bytes"
        const val KEY_TOTAL = "total"
        const val KEY_FILE_PATH = "file_path"
        const val KEY_ERROR = "error"
        const val CHANNEL_ID = "downloads"
        private const val NOTIFICATION_ID = 4201
        private const val BUFFER_SIZE = 64 * 1024
        private const val PROGRESS_INTERVAL_MS = 500L
        private const val MAX_RETRIES = 5

        private val client: OkHttpClient by lazy {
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
// File: app/src/main/java/com/example/app/DownloadRepository.kt
package com.example.app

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
import java.util.concurrent.TimeUnit

class DownloadRepository(context: Context) {

    private val workManager = WorkManager.getInstance(context.applicationContext)

    fun enqueue(url: String, fileName: String, wifiOnly: Boolean) {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(if (wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED)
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
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
            .setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)
            .addTag(TAG)
            .build()

        workManager.enqueueUniqueWork(UNIQUE_NAME, ExistingWorkPolicy.KEEP, request)
    }

    fun cancel() {
        workManager.cancelUniqueWork(UNIQUE_NAME)
    }

    fun observe(): Flow<DownloadState> =
        workManager.getWorkInfosForUniqueWorkLiveData(UNIQUE_NAME).asFlow().map { infos ->
            val info = infos.firstOrNull() ?: return@map DownloadState.Idle
            when (info.state) {
                WorkInfo.State.ENQUEUED, WorkInfo.State.BLOCKED -> DownloadState.Queued
                WorkInfo.State.RUNNING -> DownloadState.Running(
                    percent = info.progress.getInt(DownloadWorker.KEY_PROGRESS, -1),
                    bytes = info.progress.getLong(DownloadWorker.KEY_BYTES, 0L),
                    total = info.progress.getLong(DownloadWorker.KEY_TOTAL, -1L)
                )
                WorkInfo.State.SUCCEEDED -> DownloadState.Completed(
                    info.outputData.getString(DownloadWorker.KEY_FILE_PATH).orEmpty()
                )
                WorkInfo.State.FAILED -> DownloadState.Failed(
                    info.outputData.getString(DownloadWorker.KEY_ERROR) ?: "Download failed"
                )
                WorkInfo.State.CANCELLED -> DownloadState.Cancelled
            }
        }

    companion object {
        private const val UNIQUE_NAME = "large_file_download"
        private const val TAG = "download"
    }
}

sealed interface DownloadState {
    data object Idle : DownloadState
    data object Queued : DownloadState
    data class Running(val percent: Int, val bytes: Long, val total: Long) : DownloadState
    data class Completed(val path: String) : DownloadState
    data class Failed(val message: String) : DownloadState
    data object Cancelled : DownloadState
}
```

```kotlin
// File: app/src/main/java/com/example/app/MainViewModel.kt
package com.example.app

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class MainViewModel(application: Application) : AndroidViewModel(application) {

    private val repository = DownloadRepository(application)

    val state: StateFlow<DownloadState> = repository.observe()
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), DownloadState.Idle)

    fun startDownload(url: String, wifiOnly: Boolean) {
        val trimmed = url.trim()
        if (trimmed.isEmpty()) return
        val name = trimmed.substringAfterLast('/').substringBefore('?').ifBlank { "download.bin" }
        repository.enqueue(trimmed, name, wifiOnly)
    }

    fun cancel() = repository.cancel()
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
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel

class MainActivity : ComponentActivity() {

    private val notificationPermission =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            notificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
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

@Composable
fun DownloadScreen(viewModel: MainViewModel = viewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    var url by rememberSaveable { mutableStateOf("https://speed.hetzner.de/100MB.bin") }
    var wifiOnly by rememberSaveable { mutableStateOf(false) }
    val active = state is DownloadState.Queued || state is DownloadState.Running

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = url,
            onValueChange = { url = it },
            label = { Text("File URL") },
            singleLine = true,
            enabled = !active,
            modifier = Modifier.fillMaxWidth()
        )
        Row(verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = wifiOnly, onCheckedChange = { wifiOnly = it }, enabled = !active)
            Text("Wi-Fi only")
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { viewModel.startDownload(url, wifiOnly) }, enabled = !active) {
                Text("Download")
            }
            OutlinedButton(onClick = viewModel::cancel, enabled = active) {
                Text("Cancel")
            }
        }

        when (val s = state) {
            DownloadState.Idle -> Text("Idle")
            DownloadState.Queued -> Text("Waiting for constraints…")
            is DownloadState.Running -> {
                if (s.percent >= 0) {
                    LinearProgressIndicator(progress = { s.percent / 100f }, modifier = Modifier.fillMaxWidth())
                    Text("${s.percent}% (${formatBytes(s.bytes)} / ${formatBytes(s.total)})")
                } else {
                    LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                    Text("Downloaded ${formatBytes(s.bytes)}")
                }
            }
            is DownloadState.Completed -> Text("Saved to ${s.path}")
            is DownloadState.Failed -> Text("Failed: ${s.message}", color = MaterialTheme.colorScheme.error)
            DownloadState.Cancelled -> Text("Cancelled")
        }
    }
}

private fun formatBytes(bytes: Long): String {
    if (bytes < 0) return "?"
    val mb = bytes / (1024.0 * 1024.0)
    return if (mb >= 1) String.format("%.1f MB", mb) else String.format("%.0f KB", bytes / 1024.0)
}
```


---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [lint DefaultLocale] MainActivity.kt:108 Implicitly using the default locale is a common source of bugs: Use `String.format(Locale, ...)` instead
- [lint DefaultLocale] MainActivity.kt:108 Implicitly using the default locale is a common source of bugs: Use `String.format(Locale, ...)` instead
- [detekt ModifierMissing] MainActivity.kt:55 This @Composable function emits content but doesn't have a modifier parameter. See https://mrmans0n.github.io/compose-rules/rules/#when-should-i-expose-modifier-parameters for more information.
- [detekt ImplicitDefaultLocale] MainActivity.kt:108 String.format("%.1f MB", mb) uses implicitly default locale for string formatting.
- [detekt ImplicitDefaultLocale] MainActivity.kt:108 String.format("%.0f KB", bytes / 1024.0) uses implicitly default locale for string formatting.
- [detekt MagicNumber] MainActivity.kt:107 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] MainActivity.kt:107 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] MainActivity.kt:108 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt LongMethod] DownloadWorker.kt:30 The function doWork is too long (75). The maximum length is 60.
- [detekt CyclomaticComplexMethod] DownloadWorker.kt:30 The function doWork appears to be too complex based on Cyclomatic Complexity (complexity: 30). Defined complexity threshold for methods is set to '15'
- [detekt SwallowedException] DownloadWorker.kt:47 The caught exception is swallowed. The original exception could be lost.
- [detekt MagicNumber] DownloadWorker.kt:58 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] DownloadWorker.kt:58 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] DownloadWorker.kt:58 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] DownloadWorker.kt:58 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] DownloadWorker.kt:67 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] DownloadWorker.kt:86 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] DownloadWorker.kt:134 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] MainViewModel.kt:15 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] DownloadRepository.kt:36 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
