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

// File: gradle/libs.versions.toml (additions)
```toml
[versions]
agp = "8.5.2"
kotlin = "2.0.20"
coreKtx = "1.13.1"
lifecycle = "2.8.5"
activityCompose = "1.9.2"
composeBom = "2024.09.00"
coil = "2.7.0"

[libraries]
androidx-core-ktx = { group = "androidx.core", name = "core-ktx", version.ref = "coreKtx" }
androidx-lifecycle-runtime-ktx = { group = "androidx.lifecycle", name = "lifecycle-runtime-ktx", version.ref = "lifecycle" }
androidx-lifecycle-runtime-compose = { group = "androidx.lifecycle", name = "lifecycle-runtime-compose", version.ref = "lifecycle" }
androidx-lifecycle-viewmodel-compose = { group = "androidx.lifecycle", name = "lifecycle-viewmodel-compose", version.ref = "lifecycle" }
androidx-activity-compose = { group = "androidx.activity", name = "activity-compose", version.ref = "activityCompose" }
androidx-compose-bom = { group = "androidx.compose", name = "compose-bom", version.ref = "composeBom" }
androidx-ui = { group = "androidx.compose.ui", name = "ui" }
androidx-material3 = { group = "androidx.compose.material3", name = "material3" }
androidx-ui-tooling-preview = { group = "androidx.compose.ui", name = "ui-tooling-preview" }
coil-compose = { group = "io.coil-kt", name = "coil-compose", version.ref = "coil" }

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }
kotlin-compose = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
```

// File: app/build.gradle.kts
```kotlin
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}

android {
    namespace = "com.example.camera"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.camera"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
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
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.ui)
    implementation(libs.androidx.material3)
    implementation(libs.androidx.ui.tooling.preview)
    implementation(libs.coil.compose)
}
```

// File: app/src/main/AndroidManifest.xml
```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.CAMERA" />

    <uses-feature
        android:name="android.hardware.camera"
        android:required="false" />

    <application
        android:allowBackup="true"
        android:label="Camera Demo"
        android:supportsRtl="true"
        android:theme="@style/Theme.Material3.DayNight.NoActionBar">

        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <provider
            android:name="androidx.core.content.FileProvider"
            android:authorities="${applicationId}.fileprovider"
            android:exported="false"
            android:grantUriPermissions="true">
            <meta-data
                android:name="android.support.FILE_PROVIDER_PATHS"
                android:resource="@xml/file_paths" />
        </provider>
    </application>

    <queries>
        <intent>
            <action android:name="android.media.action.IMAGE_CAPTURE" />
        </intent>
    </queries>
</manifest>
```

// File: app/src/main/res/xml/file_paths.xml
```xml
<?xml version="1.0" encoding="utf-8"?>
<paths>
    <cache-path
        name="photos"
        path="photos/" />
</paths>
```

// File: app/src/main/java/com/example/camera/PhotoFileProvider.kt
```kotlin
package com.example.camera

import android.content.Context
import android.net.Uri
import androidx.core.content.FileProvider
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

object PhotoFileProvider {

    private const val PHOTO_DIR = "photos"

    fun createPhotoUri(context: Context): Uri {
        val dir = File(context.cacheDir, PHOTO_DIR).apply { mkdirs() }
        val timestamp = SimpleDateFormat("yyyyMMdd_HHmmss_SSS", Locale.US).format(Date())
        val file = File.createTempFile("IMG_$timestamp", ".jpg", dir)
        return FileProvider.getUriForFile(
            context,
            "${context.packageName}.fileprovider",
            file
        )
    }
}
```

// File: app/src/main/java/com/example/camera/CameraUiState.kt
```kotlin
package com.example.camera

import android.net.Uri

data class CameraUiState(
    val photoUri: Uri? = null,
    val pendingUri: Uri? = null,
    val permissionDenied: Boolean = false,
    val permanentlyDenied: Boolean = false,
    val errorMessage: String? = null
)
```

// File: app/src/main/java/com/example/camera/CameraViewModel.kt
```kotlin
package com.example.camera

import android.net.Uri
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

class CameraViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        CameraUiState(
            photoUri = savedStateHandle.get<String>(KEY_PHOTO)?.let(Uri::parse),
            pendingUri = savedStateHandle.get<String>(KEY_PENDING)?.let(Uri::parse)
        )
    )
    val uiState: StateFlow<CameraUiState> = _uiState.asStateFlow()

    fun onCaptureRequested(uri: Uri) {
        savedStateHandle[KEY_PENDING] = uri.toString()
        _uiState.update {
            it.copy(
                pendingUri = uri,
                permissionDenied = false,
                permanentlyDenied = false,
                errorMessage = null
            )
        }
    }

    fun onPictureTaken(success: Boolean) {
        val pending = _uiState.value.pendingUri
        savedStateHandle.remove<String>(KEY_PENDING)
        if (success && pending != null) {
            savedStateHandle[KEY_PHOTO] = pending.toString()
            _uiState.update {
                it.copy(photoUri = pending, pendingUri = null, errorMessage = null)
            }
        } else {
            _uiState.update { it.copy(pendingUri = null) }
        }
    }

    fun onPermissionResult(granted: Boolean, shouldShowRationale: Boolean) {
        _uiState.update {
            if (granted) {
                it.copy(permissionDenied = false, permanentlyDenied = false)
            } else {
                it.copy(
                    permissionDenied = true,
                    permanentlyDenied = !shouldShowRationale
                )
            }
        }
    }

    fun onError(message: String) {
        _uiState.update { it.copy(errorMessage = message, pendingUri = null) }
    }

    fun onErrorShown() {
        _uiState.update { it.copy(errorMessage = null) }
    }

    private companion object {
        const val KEY_PHOTO = "photo_uri"
        const val KEY_PENDING = "pending_uri"
    }
}
```

// File: app/src/main/java/com/example/camera/CameraScreen.kt
```kotlin
package com.example.camera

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
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.weight
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import coil.compose.AsyncImage

@Composable
fun CameraScreen(
    viewModel: CameraViewModel = viewModel()
) {
    val context = LocalContext.current
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val snackbarHostState = remember { SnackbarHostState() }

    val takePictureLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.TakePicture()
    ) { success ->
        viewModel.onPictureTaken(success)
    }

    fun launchCamera() {
        try {
            val uri = PhotoFileProvider.createPhotoUri(context)
            viewModel.onCaptureRequested(uri)
            takePictureLauncher.launch(uri)
        } catch (e: ActivityNotFoundException) {
            viewModel.onError(context.getString(R.string.error_no_camera_app))
        } catch (e: Exception) {
            viewModel.onError(context.getString(R.string.error_generic))
        }
    }

    val permissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { granted ->
        val activity = context.findActivity()
        val showRationale = activity?.let {
            androidx.core.app.ActivityCompat.shouldShowRequestPermissionRationale(
                it,
                Manifest.permission.CAMERA
            )
        } ?: false
        viewModel.onPermissionResult(granted, showRationale)
        if (granted) launchCamera()
    }

    fun onTakePhotoClicked() {
        val granted = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED
        if (granted) {
            launchCamera()
        } else {
            permissionLauncher.launch(Manifest.permission.CAMERA)
        }
    }

    LaunchedEffect(state.errorMessage) {
        state.errorMessage?.let {
            snackbarHostState.showSnackbar(it)
            viewModel.onErrorShown()
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            val photo = state.photoUri
            if (photo != null) {
                AsyncImage(
                    model = photo,
                    contentDescription = stringResource(R.string.cd_captured_photo),
                    contentScale = ContentScale.Fit,
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f)
                )
            } else {
                Text(
                    text = stringResource(R.string.no_photo_yet),
                    style = MaterialTheme.typography.bodyLarge,
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f)
                        .padding(top = 48.dp)
                )
            }

            if (state.permissionDenied) {
                PermissionDeniedBanner(
                    permanentlyDenied = state.permanentlyDenied,
                    onOpenSettings = { context.openAppSettings() }
                )
            }

            Button(
                onClick = ::onTakePhotoClicked,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(
                    text = stringResource(
                        if (photo == null) R.string.take_photo else R.string.retake_photo
                    )
                )
            }
            Spacer(modifier = Modifier.height(8.dp))
        }
    }
}

@Composable
private fun PermissionDeniedBanner(
    permanentlyDenied: Boolean,
    onOpenSettings: () -> Unit
) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Text(
            text = stringResource(
                if (permanentlyDenied) R.string.permission_denied_permanent
                else R.string.permission_denied_rationale
            ),
            color = MaterialTheme.colorScheme.error,
            style = MaterialTheme.typography.bodyMedium
        )
        if (permanentlyDenied) {
            OutlinedButton(onClick = onOpenSettings) {
                Text(stringResource(R.string.open_settings))
            }
        }
    }
}

private fun Context.findActivity(): Activity? {
    var ctx: Context = this
    while (ctx is ContextWrapper) {
        if (ctx is Activity) return ctx
        ctx = ctx.baseContext
    }
    return null
}

private fun Context.openAppSettings() {
    val intent = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
        Uri.fromParts("package", packageName, null)
    ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    try {
        startActivity(intent)
    } catch (_: ActivityNotFoundException) {
        // No settings screen available; nothing else to do.
    }
}
```

// File: app/src/main/java/com/example/camera/MainActivity.kt
```kotlin
package com.example.camera

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.material3.MaterialTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme {
                CameraScreen()
            }
        }
    }
}
```

// File: app/src/main/res/values/strings.xml
```xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">Camera Demo</string>
    <string name="take_photo">Take photo</string>
    <string name="retake_photo">Retake photo</string>
    <string name="no_photo_yet">No photo yet. Tap the button to take one.</string>
    <string name="cd_captured_photo">Captured photo</string>
    <string name="permission_denied_rationale">Camera permission is needed to take a photo. Tap Take photo to try again.</string>
    <string name="permission_denied_permanent">Camera permission was denied. Enable it in app settings to take photos.</string>
    <string name="open_settings">Open settings</string>
    <string name="error_no_camera_app">No camera app is available on this device.</string>
    <string name="error_generic">Could not start the camera.</string>
</resources>
```


---
The project did not compile. First compiler errors:
- e: projects/sonnet/T04/s1/app/src/main/java/com/example/camera/CameraScreen.kt:21:43 Cannot access 'val RowColumnParentData?.weight: Float': it is internal in file.

Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt ModifierMissing] src/main/java/com/example/camera/CameraScreen.kt:45 This @Composable function emits content but doesn't have a modifier parameter. See https://mrmans0n.github.io/compose-rules/rules/#when-should-i-expose-modifier-parameters for more information.
- [detekt LongMethod] src/main/java/com/example/camera/CameraScreen.kt:45 The function CameraScreen is too long (79). The maximum length is 60.
- [detekt TooGenericExceptionCaught] src/main/java/com/example/camera/CameraScreen.kt:65 The caught exception is too generic. Prefer catching specific exceptions to the case that is currently handled.
- [detekt SwallowedException] src/main/java/com/example/camera/CameraScreen.kt:63 The caught exception is swallowed. The original exception could be lost.
- [detekt SwallowedException] src/main/java/com/example/camera/CameraScreen.kt:65 The caught exception is swallowed. The original exception could be lost.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
