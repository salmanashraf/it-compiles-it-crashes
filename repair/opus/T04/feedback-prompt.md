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
rootProject.name = "CameraCapture"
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
    composeOptions {
        kotlinCompilerExtensionVersion = "1.5.14"
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.06.00")
    implementation(composeBom)

    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.4")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.4")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.4")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    implementation("io.coil-kt:coil-compose:2.6.0")

    debugImplementation("androidx.compose.ui:ui-tooling")
}
```

```xml
<!-- File: app/src/main/AndroidManifest.xml -->
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-feature
        android:name="android.hardware.camera.any"
        android:required="false" />

    <uses-permission android:name="android.permission.CAMERA" />

    <queries>
        <intent>
            <action android:name="android.media.action.IMAGE_CAPTURE" />
        </intent>
    </queries>

    <application
        android:allowBackup="true"
        android:label="Camera Capture"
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
</manifest>
```

```xml
<!-- File: app/src/main/res/xml/file_paths.xml -->
<?xml version="1.0" encoding="utf-8"?>
<paths>
    <cache-path
        name="captured_images"
        path="images/" />
</paths>
```

```kotlin
// File: app/src/main/java/com/example/app/PhotoRepository.kt
package com.example.app

import android.content.Context
import android.net.Uri
import androidx.core.content.FileProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

class PhotoRepository(private val context: Context) {

    private val imagesDir: File
        get() = File(context.cacheDir, "images").apply { if (!exists()) mkdirs() }

    suspend fun createImageUri(): Uri = withContext(Dispatchers.IO) {
        val file = File.createTempFile("photo_${System.currentTimeMillis()}_", ".jpg", imagesDir)
        FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
    }

    suspend fun deleteImage(uri: Uri) = withContext(Dispatchers.IO) {
        runCatching { context.contentResolver.delete(uri, null, null) }
    }

    suspend fun clearOldImages(keep: Uri?) = withContext(Dispatchers.IO) {
        val keepName = keep?.lastPathSegment
        imagesDir.listFiles()?.forEach { file ->
            if (file.name != keepName) file.delete()
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/CameraUiState.kt
package com.example.app

import android.net.Uri

sealed interface PermissionStatus {
    data object Unknown : PermissionStatus
    data object Granted : PermissionStatus
    data object Denied : PermissionStatus
    data object PermanentlyDenied : PermissionStatus
}

data class CameraUiState(
    val photoUri: Uri? = null,
    val permissionStatus: PermissionStatus = PermissionStatus.Unknown,
    val showRationale: Boolean = false,
    val errorMessage: String? = null,
    val isLaunching: Boolean = false
)

sealed interface CameraEvent {
    data object RequestPermission : CameraEvent
    data class LaunchCamera(val uri: Uri) : CameraEvent
    data object OpenSettings : CameraEvent
}
```

```kotlin
// File: app/src/main/java/com/example/app/MainViewModel.kt
package com.example.app

import android.app.Application
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class MainViewModel(
    application: Application,
    private val savedStateHandle: SavedStateHandle
) : AndroidViewModel(application) {

    private val repository = PhotoRepository(application)

    private val _uiState = MutableStateFlow(
        CameraUiState(photoUri = savedStateHandle.get<Uri>(KEY_PHOTO_URI))
    )
    val uiState: StateFlow<CameraUiState> = _uiState.asStateFlow()

    private val _events = Channel<CameraEvent>(Channel.BUFFERED)
    val events = _events.receiveAsFlow()

    private var pendingUri: Uri?
        get() = savedStateHandle[KEY_PENDING_URI]
        set(value) { savedStateHandle[KEY_PENDING_URI] = value }

    fun onTakePhotoClicked(hasPermission: Boolean, shouldShowRationale: Boolean) {
        when {
            hasPermission -> {
                _uiState.update { it.copy(permissionStatus = PermissionStatus.Granted) }
                launchCamera()
            }
            shouldShowRationale -> _uiState.update { it.copy(showRationale = true) }
            else -> viewModelScope.launch { _events.send(CameraEvent.RequestPermission) }
        }
    }

    fun onRationaleConfirmed() {
        _uiState.update { it.copy(showRationale = false) }
        viewModelScope.launch { _events.send(CameraEvent.RequestPermission) }
    }

    fun onRationaleDismissed() {
        _uiState.update { it.copy(showRationale = false) }
    }

    fun onPermissionResult(granted: Boolean, shouldShowRationale: Boolean) {
        if (granted) {
            _uiState.update { it.copy(permissionStatus = PermissionStatus.Granted, errorMessage = null) }
            launchCamera()
        } else {
            val status = if (shouldShowRationale) PermissionStatus.Denied else PermissionStatus.PermanentlyDenied
            _uiState.update {
                it.copy(
                    permissionStatus = status,
                    errorMessage = if (status == PermissionStatus.PermanentlyDenied)
                        "Camera permission is disabled. Enable it in Settings to take photos."
                    else
                        "Camera permission is required to take photos."
                )
            }
        }
    }

    fun onOpenSettingsClicked() {
        viewModelScope.launch { _events.send(CameraEvent.OpenSettings) }
    }

    private fun launchCamera() {
        if (_uiState.value.isLaunching) return
        _uiState.update { it.copy(isLaunching = true) }
        viewModelScope.launch {
            runCatching { repository.createImageUri() }
                .onSuccess { uri ->
                    pendingUri = uri
                    _events.send(CameraEvent.LaunchCamera(uri))
                }
                .onFailure { e ->
                    _uiState.update {
                        it.copy(isLaunching = false, errorMessage = "Could not prepare file: ${e.message}")
                    }
                }
        }
    }

    fun onCameraUnavailable() {
        val uri = pendingUri
        pendingUri = null
        viewModelScope.launch { uri?.let { repository.deleteImage(it) } }
        _uiState.update { it.copy(isLaunching = false, errorMessage = "No camera app available.") }
    }

    fun onPhotoResult(success: Boolean) {
        val uri = pendingUri
        pendingUri = null
        viewModelScope.launch {
            if (success && uri != null) {
                savedStateHandle[KEY_PHOTO_URI] = uri
                _uiState.update { it.copy(photoUri = uri, isLaunching = false, errorMessage = null) }
                repository.clearOldImages(keep = uri)
            } else {
                uri?.let { repository.deleteImage(it) }
                _uiState.update { it.copy(isLaunching = false) }
            }
        }
    }

    fun onErrorShown() {
        _uiState.update { it.copy(errorMessage = null) }
    }

    private companion object {
        const val KEY_PHOTO_URI = "photo_uri"
        const val KEY_PENDING_URI = "pending_uri"
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/CameraScreen.kt
package com.example.app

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
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import coil.compose.AsyncImage

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CameraScreen(viewModel: MainViewModel = viewModel()) {
    val context = LocalContext.current
    val activity = remember(context) { context.findActivity() }
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val snackbarHostState = remember { SnackbarHostState() }

    val takePictureLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.TakePicture()
    ) { success -> viewModel.onPhotoResult(success) }

    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        val rationale = activity?.let {
            ActivityCompat.shouldShowRequestPermissionRationale(it, Manifest.permission.CAMERA)
        } ?: false
        viewModel.onPermissionResult(granted, rationale)
    }

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            when (event) {
                CameraEvent.RequestPermission -> permissionLauncher.launch(Manifest.permission.CAMERA)
                is CameraEvent.LaunchCamera -> try {
                    takePictureLauncher.launch(event.uri)
                } catch (e: ActivityNotFoundException) {
                    viewModel.onCameraUnavailable()
                }
                CameraEvent.OpenSettings -> context.openAppSettings()
            }
        }
    }

    LaunchedEffect(state.errorMessage) {
        state.errorMessage?.let {
            snackbarHostState.showSnackbar(it)
            viewModel.onErrorShown()
        }
    }

    if (state.showRationale) {
        AlertDialog(
            onDismissRequest = viewModel::onRationaleDismissed,
            title = { Text("Camera access needed") },
            text = { Text("This app needs access to your camera to take a photo.") },
            confirmButton = {
                TextButton(onClick = viewModel::onRationaleConfirmed) { Text("Continue") }
            },
            dismissButton = {
                TextButton(onClick = viewModel::onRationaleDismissed) { Text("Not now") }
            }
        )
    }

    Scaffold(
        topBar = { TopAppBar(title = { Text("Camera Capture") }) },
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
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f),
                contentAlignment = Alignment.Center
            ) {
                PhotoPreview(uri = state.photoUri)
            }

            Button(
                onClick = {
                    val granted = ContextCompat.checkSelfPermission(
                        context, Manifest.permission.CAMERA
                    ) == PackageManager.PERMISSION_GRANTED
                    val rationale = activity?.let {
                        ActivityCompat.shouldShowRequestPermissionRationale(it, Manifest.permission.CAMERA)
                    } ?: false
                    viewModel.onTakePhotoClicked(granted, rationale)
                },
                enabled = !state.isLaunching,
                modifier = Modifier.fillMaxWidth()
            ) {
                if (state.isLaunching) {
                    CircularProgressIndicator(
                        modifier = Modifier.height(20.dp),
                        strokeWidth = 2.dp,
                        color = MaterialTheme.colorScheme.onPrimary
                    )
                } else {
                    Text(if (state.photoUri == null) "Take photo" else "Retake photo")
                }
            }

            if (state.permissionStatus == PermissionStatus.PermanentlyDenied) {
                OutlinedButton(
                    onClick = viewModel::onOpenSettingsClicked,
                    modifier = Modifier.fillMaxWidth()
                ) { Text("Open settings") }
            }
            Spacer(Modifier.height(8.dp))
        }
    }
}

@Composable
private fun PhotoPreview(uri: Uri?) {
    if (uri == null) {
        Text(
            text = "No photo yet",
            style = MaterialTheme.typography.bodyLarge,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    } else {
        AsyncImage(
            model = uri,
            contentDescription = "Captured photo",
            contentScale = ContentScale.Fit,
            modifier = Modifier.fillMaxSize()
        )
    }
}

private fun Context.findActivity(): Activity? {
    var ctx = this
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
    startActivity(intent)
}
```

```kotlin
// File: app/src/main/java/com/example/app/MainActivity.kt
package com.example.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme(
                colorScheme = if (isSystemInDarkTheme()) darkColorScheme() else lightColorScheme()
            ) {
                Surface {
                    CameraScreen()
                }
            }
        }
    }
}
```

```
// File: app/proguard-rules.pro
# No additional rules required.
```


---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt ModifierMissing] CameraScreen.kt:51 This @Composable function emits content but doesn't have a modifier parameter. See https://mrmans0n.github.io/compose-rules/rules/#when-should-i-expose-modifier-parameters for more information.
- [detekt LongMethod] CameraScreen.kt:51 The function CameraScreen is too long (101). The maximum length is 60.
- [detekt SwallowedException] CameraScreen.kt:76 The caught exception is swallowed. The original exception could be lost.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
