You are an Android developer. Write production-ready Kotlin code for the task below.

Task: Request location permission and show the user's current coordinates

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
rootProject.name = "LocationApp"
include(":app")
```

```kotlin
// File: build.gradle.kts
plugins {
    id("com.android.application") version "8.5.2" apply false
    id("org.jetbrains.kotlin.android") version "2.0.20" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.0.20" apply false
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
    val composeBom = platform("androidx.compose:compose-bom:2024.09.00")
    implementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui-tooling-preview")
    debugImplementation("androidx.compose.ui:ui-tooling")

    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.2")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.5")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.5")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.5")

    implementation("com.google.android.gms:play-services-location:21.3.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-play-services:1.8.1")
}
```

```xml
<!-- File: app/src/main/AndroidManifest.xml -->
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />

    <uses-feature
        android:name="android.hardware.location"
        android:required="false" />

    <application
        android:allowBackup="true"
        android:label="@string/app_name"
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
    </application>
</manifest>
```

```xml
<!-- File: app/src/main/res/values/strings.xml -->
<resources>
    <string name="app_name">Location App</string>
</resources>
```

```kotlin
// File: app/src/main/java/com/example/app/LocationRepository.kt
package com.example.app

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.LocationManager
import androidx.core.content.ContextCompat
import androidx.core.location.LocationManagerCompat
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import kotlinx.coroutines.tasks.await

data class Coordinates(
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Float?
)

class LocationUnavailableException(message: String) : Exception(message)

class LocationRepository(context: Context) {

    private val appContext = context.applicationContext
    private val client = LocationServices.getFusedLocationProviderClient(appContext)

    fun hasFinePermission(): Boolean =
        ContextCompat.checkSelfPermission(
            appContext, Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

    fun hasCoarsePermission(): Boolean =
        ContextCompat.checkSelfPermission(
            appContext, Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

    fun hasAnyPermission(): Boolean = hasFinePermission() || hasCoarsePermission()

    fun isLocationEnabled(): Boolean {
        val lm = appContext.getSystemService(Context.LOCATION_SERVICE) as LocationManager
        return LocationManagerCompat.isLocationEnabled(lm)
    }

    @SuppressLint("MissingPermission")
    suspend fun getCurrentLocation(): Coordinates {
        if (!hasAnyPermission()) throw SecurityException("Location permission not granted")
        if (!isLocationEnabled()) throw LocationUnavailableException("Location services are disabled")

        val priority = if (hasFinePermission()) {
            Priority.PRIORITY_HIGH_ACCURACY
        } else {
            Priority.PRIORITY_BALANCED_POWER_ACCURACY
        }

        val cts = CancellationTokenSource()
        try {
            val location = client.getCurrentLocation(priority, cts.token).await()
                ?: client.lastLocation.await()
                ?: throw LocationUnavailableException("Unable to determine location")
            return Coordinates(
                latitude = location.latitude,
                longitude = location.longitude,
                accuracyMeters = if (location.hasAccuracy()) location.accuracy else null
            )
        } finally {
            cts.cancel()
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/MainViewModel.kt
package com.example.app

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

sealed interface LocationUiState {
    data object NeedsPermission : LocationUiState
    data object PermissionDenied : LocationUiState
    data object PermissionPermanentlyDenied : LocationUiState
    data object LocationDisabled : LocationUiState
    data object Loading : LocationUiState
    data class Success(val coordinates: Coordinates, val isApproximate: Boolean) : LocationUiState
    data class Error(val message: String) : LocationUiState
}

class MainViewModel(application: Application) : AndroidViewModel(application) {

    private val repository = LocationRepository(application)

    private val _uiState = MutableStateFlow<LocationUiState>(
        if (repository.hasAnyPermission()) LocationUiState.Loading else LocationUiState.NeedsPermission
    )
    val uiState: StateFlow<LocationUiState> = _uiState.asStateFlow()

    private var fetchJob: Job? = null

    fun onScreenResumed() {
        if (repository.hasAnyPermission()) {
            val current = _uiState.value
            if (current !is LocationUiState.Success && current !is LocationUiState.Loading) {
                fetchLocation()
            } else if (current is LocationUiState.Loading && fetchJob == null) {
                fetchLocation()
            }
        } else if (_uiState.value is LocationUiState.Success || _uiState.value is LocationUiState.Loading) {
            _uiState.value = LocationUiState.NeedsPermission
        }
    }

    fun onPermissionResult(granted: Boolean, shouldShowRationale: Boolean) {
        when {
            granted -> fetchLocation()
            shouldShowRationale -> _uiState.value = LocationUiState.PermissionDenied
            else -> _uiState.value = LocationUiState.PermissionPermanentlyDenied
        }
    }

    fun fetchLocation() {
        fetchJob?.cancel()
        fetchJob = viewModelScope.launch {
            _uiState.value = LocationUiState.Loading
            try {
                if (!repository.isLocationEnabled()) {
                    _uiState.value = LocationUiState.LocationDisabled
                    return@launch
                }
                val coords = repository.getCurrentLocation()
                _uiState.value = LocationUiState.Success(
                    coordinates = coords,
                    isApproximate = !repository.hasFinePermission()
                )
            } catch (e: CancellationException) {
                throw e
            } catch (e: SecurityException) {
                _uiState.value = LocationUiState.NeedsPermission
            } catch (e: LocationUnavailableException) {
                _uiState.update { LocationUiState.Error(e.message ?: "Location unavailable") }
            } catch (e: Exception) {
                _uiState.value = LocationUiState.Error(e.localizedMessage ?: "Unknown error")
            } finally {
                fetchJob = null
            }
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/MainActivity.kt
package com.example.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.ui.Modifier

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    LocationScreen()
                }
            }
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/LocationScreen.kt
package com.example.app

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.app.ActivityCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import java.util.Locale

private val LOCATION_PERMISSIONS = arrayOf(
    Manifest.permission.ACCESS_FINE_LOCATION,
    Manifest.permission.ACCESS_COARSE_LOCATION
)

@Composable
fun LocationScreen(viewModel: MainViewModel = viewModel()) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current

    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { results ->
        val granted = results.values.any { it }
        val activity = context.findActivity()
        val rationale = activity != null && LOCATION_PERMISSIONS.any {
            ActivityCompat.shouldShowRequestPermissionRationale(activity, it)
        }
        viewModel.onPermissionResult(granted, rationale)
    }

    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
        viewModel.onScreenResumed()
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .safeDrawingPadding()
            .padding(24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        when (val s = state) {
            LocationUiState.NeedsPermission -> MessageWithAction(
                message = "This app needs your location to show your current coordinates.",
                actionLabel = "Grant permission",
                onAction = { permissionLauncher.launch(LOCATION_PERMISSIONS) }
            )

            LocationUiState.PermissionDenied -> MessageWithAction(
                message = "Location permission was denied. Your coordinates can't be shown without it.",
                actionLabel = "Try again",
                onAction = { permissionLauncher.launch(LOCATION_PERMISSIONS) }
            )

            LocationUiState.PermissionPermanentlyDenied -> MessageWithAction(
                message = "Location permission is permanently denied. Enable it in app settings.",
                actionLabel = "Open settings",
                onAction = { context.openAppSettings() }
            )

            LocationUiState.LocationDisabled -> MessageWithAction(
                message = "Location services are turned off.",
                actionLabel = "Open location settings",
                onAction = {
                    context.startActivity(
                        Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    )
                },
                secondaryLabel = "Retry",
                onSecondary = viewModel::fetchLocation
            )

            LocationUiState.Loading -> {
                CircularProgressIndicator()
                Spacer(Modifier.height(16.dp))
                Text("Getting your location…")
            }

            is LocationUiState.Success -> {
                Text("Your current location", style = MaterialTheme.typography.titleLarge)
                Spacer(Modifier.height(16.dp))
                Text(
                    "Latitude: ${s.coordinates.latitude.format()}",
                    style = MaterialTheme.typography.bodyLarge
                )
                Text(
                    "Longitude: ${s.coordinates.longitude.format()}",
                    style = MaterialTheme.typography.bodyLarge
                )
                s.coordinates.accuracyMeters?.let {
                    Text(
                        "Accuracy: ±${String.format(Locale.US, "%.0f", it)} m",
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
                if (s.isApproximate) {
                    Spacer(Modifier.height(8.dp))
                    Text(
                        "Approximate location only",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                Spacer(Modifier.height(24.dp))
                Button(onClick = viewModel::fetchLocation) { Text("Refresh") }
            }

            is LocationUiState.Error -> MessageWithAction(
                message = s.message,
                actionLabel = "Retry",
                onAction = viewModel::fetchLocation
            )
        }
    }
}

@Composable
private fun MessageWithAction(
    message: String,
    actionLabel: String,
    onAction: () -> Unit,
    secondaryLabel: String? = null,
    onSecondary: (() -> Unit)? = null
) {
    Text(message, textAlign = TextAlign.Center, style = MaterialTheme.typography.bodyLarge)
    Spacer(Modifier.height(24.dp))
    Button(onClick = onAction) { Text(actionLabel) }
    if (secondaryLabel != null && onSecondary != null) {
        Spacer(Modifier.height(8.dp))
        OutlinedButton(onClick = onSecondary) { Text(secondaryLabel) }
    }
}

private fun Double.format(): String = String.format(Locale.US, "%.6f", this)

private fun Context.findActivity(): Activity? {
    var ctx = this
    while (ctx is ContextWrapper) {
        if (ctx is Activity) return ctx
        ctx = ctx.baseContext
    }
    return null
}

private fun Context.openAppSettings() {
    startActivity(
        Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null))
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    )
}
```

```
# File: app/proguard-rules.pro
# No additional rules required; Play Services and Compose ship consumer rules.
```


---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt ModifierMissing] LocationScreen.kt:44 This @Composable function emits content but doesn't have a modifier parameter. See https://mrmans0n.github.io/compose-rules/rules/#when-should-i-expose-modifier-parameters for more information.
- [detekt MultipleEmitters] LocationScreen.kt:148 Composable functions should only be emitting content into the composition from one source at their top level. See https://mrmans0n.github.io/compose-rules/rules/#do-not-emit-multiple-pieces-of-content
- [detekt LongMethod] LocationScreen.kt:44 The function LocationScreen is too long (93). The maximum length is 60.
- [detekt TooGenericExceptionCaught] MainViewModel.kt:76 The caught exception is too generic. Prefer catching specific exceptions to the case that is currently handled.
- [detekt SwallowedException] MainViewModel.kt:72 The caught exception is swallowed. The original exception could be lost.
- [detekt ThrowsCount] LocationRepository.kt:46 Too many throw statements in the function getCurrentLocation. The maximum number of allowed throw statements is 2.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
