You are an Android developer. Write production-ready Kotlin code for the task below.

Task: Take a photo with the camera and display it, handling the permission

Requirements:
- Language: Kotlin, targeting Android API 34, minSdk 24
- Use Jetpack libraries where appropriate (ViewModel, Coroutines, Room, Retrofit, Compose or XML views as you see fit)
- Return complete, compilable files only — include package names and imports
- Label each file with its path, e.g. // File: app/src/main/java/com/example/app/MainViewModel.kt
- Include any AndroidManifest.xml changes and Gradle dependencies needed
- Do not explain the code; output code only

---
Below is the answer you previously gave to this request.

# Camera capture with permission handling (Kotlin, Compose, API 34, minSdk 24)

```kotlin
// File: build.gradle.kts (project root)
plugins {
    id("com.android.application") version "8.6.0" apply false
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

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.09.00")
    implementation(composeBom)
    androidTestImplementation(composeBom)

    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.6")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.6")
    implementation("com.google.android.material:material:1.12.0")
    implementation("io.coil-kt:coil-compose:2.7.0")
}
```

```xml
<!-- File: app/src/main/AndroidManifest.xml -->
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.CAMERA" />

    <uses-feature
        android:name="android.hardware.camera.any"
        android:required="false" />

    <application
        android:allowBackup="true"
        android:label="@string/app_name"
        android:supportsRtl="true"
        android:theme="@style/Theme.Material3.DayNight.NoActionBar">

        <provider
            android:name="androidx.core.content.FileProvider"
            android:authorities="${applicationId}.fileprovider"
            android:exported="false"
            android:grantUriPermissions="true">
            <meta-data
                android:name="android.support.FILE_PROVIDER_PATHS"
                android:resource="@xml/file_paths" />
        </provider>

        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

    </application>

</manifest>
```

```xml
<!-- File: app/src/main/res/xml/file_paths.xml -->
<?xml version="1.0" encoding="utf-8"?>
<paths>
    <cache-path
        name="captured_images"
        path="captured_images/" />
</paths>
```

```kotlin
// File: app/src/main/java/com/example/app/MainActivity.kt
package com.example.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import com.example.app.ui.CameraScreen

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme {
                Surface {
                    CameraScreen()
                }
            }
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/CameraViewModel.kt
package com.example.app

import android.app.Application
import android.net.Uri
import androidx.core.content.FileProvider
import androidx.lifecycle.AndroidViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

data class CameraUiState(
    val photo: File? = null,
    val isCapturing: Boolean = false,
    val errorMessage: String? = null
)

class CameraViewModel(application: Application) : AndroidViewModel(application) {

    private val _uiState = MutableStateFlow(CameraUiState())
    val uiState: StateFlow<CameraUiState> = _uiState.asStateFlow()

    private var pendingFile: File? = null

    /**
     * Prepares a destination file for the next capture and returns the content Uri
     * the camera app must write into. Returns null if preparation failed.
     */
    suspend fun startCapture(): Uri? {
        val app = getApplication<Application>()
        return try {
            val file = withContext(Dispatchers.IO) { createImageFile() }
            val uri = FileProvider.getUriForFile(app, "${app.packageName}.fileprovider", file)
            pendingFile = file
            _uiState.update { it.copy(isCapturing = true, errorMessage = null) }
            uri
        } catch (e: IOException) {
            fail("Could not prepare storage for the photo.")
        } catch (e: IllegalArgumentException) {
            fail("Could not prepare storage for the photo.")
        }
    }

    /** Called with the result of the camera app. */
    fun onCaptureResult(success: Boolean) {
        val file = pendingFile
        pendingFile = null
        val saved = success && file != null && file.length() > 0L

        if (saved) {
            _uiState.value.photo?.delete()
            _uiState.update { it.copy(photo = file, isCapturing = false, errorMessage = null) }
        } else {
            file?.delete()
            _uiState.update { it.copy(isCapturing = false, errorMessage = "No photo was taken.") }
        }
    }

    private fun createImageFile(): File {
        val dir = File(getApplication<Application>().cacheDir, IMAGE_DIR).apply { mkdirs() }
        val stamp = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(Date())
        return File.createTempFile("photo_$stamp", ".jpg", dir)
    }

    private fun fail(message: String): Uri? {
        _uiState.update { it.copy(isCapturing = false, errorMessage = message) }
        return null
    }

    private companion object {
        const val IMAGE_DIR = "captured_images"
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/ui/CameraScreen.kt
package com.example.app.ui

import android.Manifest
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.ContextWrapper
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import coil.compose.AsyncImage
import com.example.app.CameraViewModel
import kotlinx.coroutines.launch

@Composable
fun CameraScreen(viewModel: CameraViewModel = viewModel()) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    val context = LocalContext.current
    val activity = remember(context) { context.findActivity() }
    val lifecycleOwner = LocalLifecycleOwner.current
    val scope = rememberCoroutineScope()

    val hasCamera = remember {
        context.packageManager.hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)
    }
    var hasPermission by remember { mutableStateOf(context.hasCameraPermission()) }
    var permanentlyDenied by rememberSaveable { mutableStateOf(false) }

    // Re-check the permission when the user returns from the system settings screen.
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                hasPermission = context.hasCameraPermission()
                if (hasPermission) permanentlyDenied = false
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }

    val requestPermission = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        hasPermission = granted
        // After a denial, shouldShowRequestPermissionRationale is false only when the
        // user chose "Don't ask again" or denied twice, so the request can no longer be shown.
        permanentlyDenied = !granted &&
            activity?.shouldShowRequestPermissionRationale(Manifest.permission.CAMERA) == false
    }

    val takePicture = rememberLauncherForActivityResult(
        ActivityResultContracts.TakePicture()
    ) { success ->
        viewModel.onCaptureResult(success)
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Box(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
            contentAlignment = Alignment.Center
        ) {
            val photo = uiState.photo
            if (photo != null) {
                AsyncImage(
                    model = photo,
                    contentDescription = "Captured photo",
                    contentScale = ContentScale.Fit,
                    modifier = Modifier.fillMaxSize()
                )
            } else {
                Text(
                    text = "No photo yet",
                    style = MaterialTheme.typography.bodyLarge,
                    textAlign = TextAlign.Center
                )
            }
        }

        uiState.errorMessage?.let { message ->
            Text(
                text = message,
                color = MaterialTheme.colorScheme.error,
                textAlign = TextAlign.Center
            )
        }

        when {
            !hasCamera -> {
                Text(
                    text = "This device has no camera.",
                    textAlign = TextAlign.Center
                )
            }

            !hasPermission && permanentlyDenied -> {
                Text(
                    text = "Camera permission is turned off. Enable it in Settings to take photos.",
                    textAlign = TextAlign.Center
                )
                OutlinedButton(
                    onClick = {
                        context.startActivity(
                            Intent(
                                Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                                Uri.fromParts("package", context.packageName, null)
                            )
                        )
                    },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Open settings")
                }
            }

            !hasPermission -> {
                Text(
                    text = "The camera is needed to take a photo.",
                    textAlign = TextAlign.Center
                )
                Button(
                    onClick = { requestPermission.launch(Manifest.permission.CAMERA) },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Grant camera permission")
                }
            }

            else -> {
                Button(
                    onClick = {
                        scope.launch {
                            val uri = viewModel.startCapture() ?: return@launch
                            try {
                                takePicture.launch(uri)
                            } catch (e: ActivityNotFoundException) {
                                viewModel.onCaptureResult(false)
                            }
                        }
                    },
                    enabled = !uiState.isCapturing,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(if (uiState.photo == null) "Take photo" else "Retake photo")
                }
            }
        }
    }
}

private fun Context.hasCameraPermission(): Boolean =
    ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) ==
        PackageManager.PERMISSION_GRANTED

private tailrec fun Context.findActivity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.findActivity()
    else -> null
}
```


---
The project did not compile. First compiler errors:
- e: projects/haiku/T04/s1/app/src/main/java/com/example/app/ui/CameraScreen.kt:30:33 Unresolved reference 'rememberSaveable'.
- e: projects/haiku/T04/s1/app/src/main/java/com/example/app/ui/CameraScreen.kt:61:30 Unresolved reference 'rememberSaveable'.

Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt ModifierMissing] ui/CameraScreen.kt:49 This @Composable function emits content but doesn't have a modifier parameter. See https://mrmans0n.github.io/compose-rules/rules/#when-should-i-expose-modifier-parameters for more information.
- [detekt LongMethod] ui/CameraScreen.kt:49 The function CameraScreen is too long (128). The maximum length is 60.
- [detekt SwallowedException] ui/CameraScreen.kt:177 The caught exception is swallowed. The original exception could be lost.
- [detekt SwallowedException] CameraViewModel.kt:44 The caught exception is swallowed. The original exception could be lost.
- [detekt SwallowedException] CameraViewModel.kt:46 The caught exception is swallowed. The original exception could be lost.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
