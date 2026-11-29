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

rootProject.name = "BackgroundDownload"
include(":app")
```

```kotlin
// File: build.gradle.kts
plugins {
    id("com.android.application") version "8.5.2" apply false
    id("org.jetbrains.kotlin.android") version "1.9.24" apply false
}
```

```properties
# File: gradle.properties
android.useAndroidX=true
kotlin.code.style=official
org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
```

```properties
# File: gradle/wrapper/gradle-wrapper.properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.7-bin.zip
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
```

```kotlin
// File: app/build.gradle.kts
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.backgrounddownload"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.backgrounddownload"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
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
    implementation("androidx.activity:activity-ktx:1.9.1")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.8.4")
    implementation("androidx.lifecycle:lifecycle-livedata-ktx:2.8.4")
    implementation("androidx.work:work-runtime-ktx:2.9.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
}
```

```xml
<!-- File: app/src/main/AndroidManifest.xml -->
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />

    <application
        android:allowBackup="false"
        android:label="Background Download"
        android:supportsRtl="true"
        android:theme="@android:style/Theme.Material.Light.NoActionBar"
        android:usesCleartextTraffic="false">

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

```xml
<!-- File: app/src/main/res/drawable/ic_download.xml -->
<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#FFFFFFFF"
        android:pathData="M19,9h-4V3H9v6H5l7,7 7,-7zM5,18v3h14v-3H5z" />
</vector>
```

```kotlin
// File: app/src/main/java/com/example/backgrounddownload/DownloadWorker.kt
package com.example.backgrounddownload

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.SystemClock
import androidx.core.app.NotificationCompat
import androidx.work.CoroutineWorker
import androidx.work.ForegroundInfo
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.net.ProtocolException
import java.util.concurrent.TimeUnit
import javax.net.ssl.SSLHandshakeException
import javax.net.ssl.SSLPeerUnverifiedException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import okhttp3.Call
import okhttp3.Callback
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

// https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running
class DownloadWorker(
    context: Context,
    parameters: WorkerParameters
) : CoroutineWorker(context, parameters) {

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val url = inputData.getString(KEY_URL)?.toHttpUrlOrNull()
            ?: return@withContext failure("Invalid download URL.")

        if (url.scheme != "https" || url.username.isNotEmpty() || url.password.isNotEmpty()) {
            return@withContext failure("An HTTPS URL without embedded credentials is required.")
        }

        val directory = File(applicationContext.filesDir, "downloads")
        val partial = File(directory, "$id.part")
        val destination = File(directory, "$id.bin")

        try {
            setForeground(foregroundInfo(0L, -1L))

            if (!directory.isDirectory && !directory.mkdirs()) {
                return@withContext failure("Cannot create the download directory.")
            }

            // A completed, atomically published file survives a process death before
            // WorkManager records success.
            if (destination.isFile) {
                return@withContext success(destination)
            }

            val request = Request.Builder()
                .url(url)
                .header("Accept-Encoding", "identity")
                .get()
                .build()

            val call = client.newCall(request)

            coroutineScope {
                // Cancels both an outstanding request and a blocking response-body read.
                val cancellationWatcher = launch(
                    Dispatchers.Default,
                    start = CoroutineStart.UNDISPATCHED
                ) {
                    try {
                        awaitCancellation()
                    } finally {
                        call.cancel()
                    }
                }

                try {
                    call.awaitResponse().use { response ->
                        if (response.code != 200) {
                            return@coroutineScope if (
                                response.code == 408 ||
                                response.code == 429 ||
                                response.code in 500..599
                            ) {
                                retryOrFail("The server is temporarily unavailable.")
                            } else {
                                failure("Download failed with HTTP ${response.code}.")
                            }
                        }

                        if (!response.request.url.isHttps) {
                            return@coroutineScope failure("An insecure redirect was rejected.")
                        }

                        val body = response.body
                            ?: return@coroutineScope failure("The server returned no content.")

                        val totalBytes = body.contentLength()
                        if (totalBytes > 0L && directory.usableSpace < totalBytes) {
                            return@coroutineScope failure("Not enough storage space.")
                        }

                        var downloadedBytes = 0L
                        var lastProgressTime = 0L

                        // Retry from byte zero so files cannot contain mixed server versions.
                        FileOutputStream(partial, false).use { output ->
                            body.byteStream().use { input ->
                                val buffer = ByteArray(64 * 1024)

                                while (true) {
                                    currentCoroutineContext().ensureActive()
                                    val count = input.read(buffer)
                                    if (count == -1) break

                                    output.write(buffer, 0, count)
                                    downloadedBytes += count

                                    val now = SystemClock.elapsedRealtime()
                                    if (now - lastProgressTime >= 1_000L) {
                                        publishProgress(downloadedBytes, totalBytes)
                                        lastProgressTime = now
                                    }
                                }
                            }
                            output.flush()
                            output.fd.sync()
                        }

                        currentCoroutineContext().ensureActive()

                        if (totalBytes >= 0L && downloadedBytes != totalBytes) {
                            throw IOException("Incomplete response body.")
                        }

                        if (!partial.renameTo(destination)) {
                            return@coroutineScope failure("Cannot publish the downloaded file.")
                        }

                        success(destination)
                    }
                } finally {
                    cancellationWatcher.cancelAndJoin()
                }
            }
        } catch (exception: CancellationException) {
            throw exception
        } catch (exception: SSLHandshakeException) {
            failure("The server certificate could not be verified.")
        } catch (exception: SSLPeerUnverifiedException) {
            failure("The server identity could not be verified.")
        } catch (exception: ProtocolException) {
            failure("The server returned an invalid response.")
        } catch (exception: IOException) {
            currentCoroutineContext().ensureActive()
            retryOrFail("The download could not be completed. Check connectivity and storage.")
        } catch (exception: Exception) {
            currentCoroutineContext().ensureActive()
            failure("The background download could not be started or completed.")
        } finally {
            // Only complete files are exposed to consumers.
            partial.delete()
        }
    }

    private suspend fun publishProgress(downloaded: Long, total: Long) {
        setProgress(
            workDataOf(
                KEY_BYTES to downloaded,
                KEY_TOTAL to total
            )
        )
        setForeground(foregroundInfo(downloaded, total))
    }

    private fun foregroundInfo(downloaded: Long, total: Long): ForegroundInfo {
        val manager = applicationContext.getSystemService(NotificationManager::class.java)

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            manager.createNotificationChannel(
                NotificationChannel(
                    CHANNEL_ID,
                    "File downloads",
                    NotificationManager.IMPORTANCE_LOW
                )
            )
        }

        val contentIntent = PendingIntent.getActivity(
            applicationContext,
            0,
            Intent(applicationContext, MainActivity::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val percent = if (total > 0L) {
            (downloaded.toDouble() / total.toDouble() * 100.0).toInt().coerceIn(0, 100)
        } else {
            0
        }

        val notification = NotificationCompat.Builder(applicationContext, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_download)
            .setContentTitle("Downloading file")
            .setContentText(
                if (total > 0L) "$percent% • $downloaded / $total bytes"
                else "$downloaded bytes downloaded"
            )
            .setContentIntent(contentIntent)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setCategory(NotificationCompat.CATEGORY_PROGRESS)
            .setProgress(100, percent, total <= 0L)
            .addAction(
                android.R.drawable.ic_menu_close_clear_cancel,
                "Cancel",
                WorkManager.getInstance(applicationContext).createCancelPendingIntent(id)
            )
            .build()

        val notificationId = id.hashCode() and Int.MAX_VALUE

        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(
                notificationId,
                notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
            )
        } else {
            ForegroundInfo(notificationId, notification)
        }
    }

    private fun retryOrFail(message: String): Result =
        if (runAttemptCount < MAX_ATTEMPTS - 1) Result.retry() else failure(message)

    private fun failure(message: String): Result =
        Result.failure(workDataOf(KEY_ERROR to message))

    private fun success(file: File): Result =
        Result.success(
            workDataOf(
                KEY_PATH to file.absolutePath,
                KEY_BYTES to file.length(),
                KEY_TOTAL to file.length()
            )
        )

    companion object {
        const val UNIQUE_WORK_NAME = "large-file-download"
        const val KEY_URL = "url"
        const val KEY_BYTES = "bytes"
        const val KEY_TOTAL = "total"
        const val KEY_PATH = "path"
        const val KEY_ERROR = "error"

        private const val CHANNEL_ID = "downloads"
        private const val MAX_ATTEMPTS = 5

        private val client = OkHttpClient.Builder()
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .followSslRedirects(false)
            .build()
    }
}

private suspend fun Call.awaitResponse(): Response =
    suspendCancellableCoroutine { continuation ->
        continuation.invokeOnCancellation { cancel() }

        enqueue(object : Callback {
            override fun onFailure(call: Call, exception: IOException) {
                if (!continuation.isCancelled) {
                    continuation.resumeWith(kotlin.Result.failure(exception))
                }
            }

            override fun onResponse(call: Call, response: Response) {
                continuation.resume(response) { response.close() }
            }
        })
    }
```

```kotlin
// File: app/src/main/java/com/example/backgrounddownload/MainViewModel.kt
package com.example.backgrounddownload

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.LiveData
import androidx.lifecycle.MutableLiveData
import androidx.lifecycle.viewModelScope
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

class MainViewModel(application: Application) : AndroidViewModel(application) {
    private val workManager = WorkManager.getInstance(application)
    private val mutableError = MutableLiveData<String?>()
    private val mutableSubmitting = MutableLiveData(false)

    val error: LiveData<String?> = mutableError
    val submitting: LiveData<Boolean> = mutableSubmitting

    val work: LiveData<List<WorkInfo>> =
        workManager.getWorkInfosForUniqueWorkLiveData(DownloadWorker.UNIQUE_WORK_NAME)

    fun download(rawUrl: String) {
        if (mutableSubmitting.value == true) return

        val url = rawUrl.trim().toHttpUrlOrNull()
        if (
            url == null ||
            !url.isHttps ||
            url.username.isNotEmpty() ||
            url.password.isNotEmpty() ||
            url.toString().toByteArray(Charsets.UTF_8).size > 8_000
        ) {
            mutableError.value = "Enter a valid HTTPS URL without embedded credentials."
            return
        }

        val request = OneTimeWorkRequestBuilder<DownloadWorker>()
            .setInputData(workDataOf(DownloadWorker.KEY_URL to url.toString()))
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .setRequiresStorageNotLow(true)
                    .build()
            )
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
            .build()

        mutableError.value = null
        mutableSubmitting.value = true

        viewModelScope.launch {
            try {
                withContext(Dispatchers.IO) {
                    workManager.enqueueUniqueWork(
                        DownloadWorker.UNIQUE_WORK_NAME,
                        ExistingWorkPolicy.KEEP,
                        request
                    ).result.get()
                }
            } catch (exception: CancellationException) {
                throw exception
            } catch (exception: Exception) {
                mutableError.value = "Could not schedule the download."
            } finally {
                mutableSubmitting.value = false
            }
        }
    }

    fun cancel() {
        viewModelScope.launch {
            try {
                withContext(Dispatchers.IO) {
                    workManager.cancelUniqueWork(DownloadWorker.UNIQUE_WORK_NAME).result.get()
                }
            } catch (exception: CancellationException) {
                throw exception
            } catch (exception: Exception) {
                mutableError.value = "Could not cancel the download."
            }
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/backgrounddownload/MainActivity.kt
package com.example.backgrounddownload

import android.Manifest
import android.os.Build
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.work.WorkInfo

class MainActivity : ComponentActivity() {
    private val viewModel: MainViewModel by viewModels()

    private lateinit var urlInput: EditText
    private lateinit var downloadButton: Button
    private lateinit var cancelButton: Button
    private lateinit var status: TextView
    private lateinit var error: TextView
    private lateinit var progress: ProgressBar

    private var active = false
    private var submitting = false

    private val notificationPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) {
        // Foreground work remains supported when notification permission is denied.
        viewModel.download(urlInput.text.toString())
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        buildContent()

        downloadButton.setOnClickListener {
            if (
                Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) !=
                android.content.pm.PackageManager.PERMISSION_GRANTED
            ) {
                notificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
            } else {
                viewModel.download(urlInput.text.toString())
            }
        }

        cancelButton.setOnClickListener { viewModel.cancel() }

        viewModel.work.observe(this) { infos ->
            val info = infos.firstOrNull { !it.state.isFinished } ?: infos.firstOrNull()
            render(info)
        }

        viewModel.submitting.observe(this) {
            submitting = it
            updateButtons()
        }

        viewModel.error.observe(this) {
            error.text = it.orEmpty()
            error.visibility = if (it == null) View.GONE else View.VISIBLE
        }
    }

    private fun buildContent() {
        val padding = (24 * resources.displayMetrics.density).toInt()

        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(padding, padding, padding, padding)
        }

        urlInput = EditText(this).apply {
            id = View.generateViewId()
            hint = "https://example.com/large-file.zip"
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
            setSingleLine(true)
            contentDescription = "Download URL"
        }

        downloadButton = Button(this).apply { text = "Download" }
        cancelButton = Button(this).apply {
            text = "Cancel download"
            isEnabled = false
        }

        status = TextView(this).apply {
            text = "Enter an HTTPS file URL."
            setTextIsSelectable(true)
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }

        error = TextView(this).apply {
            visibility = View.GONE
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }

        progress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100
            visibility = View.GONE
            contentDescription = "Download progress"
        }

        container.addView(urlInput)
        container.addView(downloadButton)
        container.addView(cancelButton)
        container.addView(progress)
        container.addView(status)
        container.addView(error)

        setContentView(ScrollView(this).apply { addView(container) })
    }

    private fun render(info: WorkInfo?) {
        active = info != null && !info.state.isFinished
        updateButtons()

        progress.visibility =
            if (info?.state == WorkInfo.State.RUNNING) View.VISIBLE else View.GONE

        if (info == null) return

        val bytes = info.progress.getLong(DownloadWorker.KEY_BYTES, 0L)
        val total = info.progress.getLong(DownloadWorker.KEY_TOTAL, -1L)

        progress.isIndeterminate = total <= 0L
        if (total > 0L) {
            progress.progress =
                (bytes.toDouble() / total.toDouble() * 100.0).toInt().coerceIn(0, 100)
        }

        status.text = when (info.state) {
            WorkInfo.State.ENQUEUED ->
                "Queued. Waiting for connectivity, storage, scheduling, or retry backoff."
            WorkInfo.State.BLOCKED -> "Waiting for prerequisite work."
            WorkInfo.State.RUNNING ->
                if (total > 0L) "$bytes / $total bytes downloaded"
                else "$bytes bytes downloaded"
            WorkInfo.State.SUCCEEDED ->
                "Download complete:\n${info.outputData.getString(DownloadWorker.KEY_PATH)}"
            WorkInfo.State.FAILED ->
                info.outputData.getString(DownloadWorker.KEY_ERROR) ?: "Download failed."
            WorkInfo.State.CANCELLED -> "Download cancelled."
        }
    }

    private fun updateButtons() {
        downloadButton.isEnabled = !active && !submitting
        urlInput.isEnabled = !active && !submitting
        cancelButton.isEnabled = active && !submitting
    }
}
```

---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [lint DataExtractionRules] src/main/AndroidManifest.xml:12 The attribute `android:allowBackup` is deprecated from Android 12 and higher and may be removed in future versions. Consider adding the attribute `android:dataExtractionRules` specifying an `@xml` res
- [lint UsableSpace] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:116 Consider also using `StorageManager#getAllocatableBytes` and `allocateBytes` which will consider clearable cached data
- [lint SetTextI18n] src/main/java/com/example/backgrounddownload/MainActivity.kt:89 String literal in `setText` can not be translated. Use Android resources instead.
- [lint SetTextI18n] src/main/java/com/example/backgrounddownload/MainActivity.kt:91 String literal in `setText` can not be translated. Use Android resources instead.
- [lint SetTextI18n] src/main/java/com/example/backgrounddownload/MainActivity.kt:96 String literal in `setText` can not be translated. Use Android resources instead.
- [detekt ComplexCondition] src/main/java/com/example/backgrounddownload/MainViewModel.kt:39 This condition is too complex (5). Defined complexity threshold for conditions is set to '4'
- [detekt TooGenericExceptionCaught] src/main/java/com/example/backgrounddownload/MainViewModel.kt:74 The caught exception is too generic. Prefer catching specific exceptions to the case that is currently handled.
- [detekt TooGenericExceptionCaught] src/main/java/com/example/backgrounddownload/MainViewModel.kt:90 The caught exception is too generic. Prefer catching specific exceptions to the case that is currently handled.
- [detekt SwallowedException] src/main/java/com/example/backgrounddownload/MainViewModel.kt:74 The caught exception is swallowed. The original exception could be lost.
- [detekt SwallowedException] src/main/java/com/example/backgrounddownload/MainViewModel.kt:90 The caught exception is swallowed. The original exception could be lost.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/MainViewModel.kt:43 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/MainViewModel.kt:57 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt LongMethod] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:48 The function doWork is too long (108). The maximum length is 60.
- [detekt CyclomaticComplexMethod] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:48 The function doWork appears to be too complex based on Cyclomatic Complexity (complexity: 32). Defined complexity threshold for methods is set to '15'
- [detekt TooGenericExceptionCaught] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:174 The caught exception is too generic. Prefer catching specific exceptions to the case that is currently handled.
- [detekt SwallowedException] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:165 The caught exception is swallowed. The original exception could be lost.
- [detekt SwallowedException] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:167 The caught exception is swallowed. The original exception could be lost.
- [detekt SwallowedException] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:169 The caught exception is swallowed. The original exception could be lost.
- [detekt SwallowedException] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:171 The caught exception is swallowed. The original exception could be lost.
- [detekt SwallowedException] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:174 The caught exception is swallowed. The original exception could be lost.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:96 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:98 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:99 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:100 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:100 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:126 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:126 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:137 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:214 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:214 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/DownloadWorker.kt:230 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/MainActivity.kt:74 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/MainActivity.kt:107 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/MainActivity.kt:137 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/backgrounddownload/MainActivity.kt:137 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
