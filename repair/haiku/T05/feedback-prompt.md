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
    implementation(platform("androidx.compose:compose-bom:2024.09.00"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.9.2")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.6")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.6")
    implementation("com.google.android.gms:play-services-location:21.3.0")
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
        android:name="android.hardware.location.gps"
        android:required="false" />

    <application
        android:allowBackup="true"
        android:label="Location"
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

```kotlin
// File: app/src/main/java/com/example/app/location/LocationRepository.kt
package com.example.app.location

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.tasks.await

data class Coordinates(
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Float?,
)

fun Context.hasLocationPermission(): Boolean =
    ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_FINE_LOCATION) ==
        PackageManager.PERMISSION_GRANTED ||
        ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_COARSE_LOCATION) ==
        PackageManager.PERMISSION_GRANTED

class LocationRepository(context: Context) {

    private val appContext = context.applicationContext
    private val fusedClient = LocationServices.getFusedLocationProviderClient(appContext)

    @SuppressLint("MissingPermission")
    suspend fun currentLocation(): Result<Coordinates> {
        if (!appContext.hasLocationPermission()) {
            return Result.failure(SecurityException("Location permission not granted"))
        }

        val cancellation = CancellationTokenSource()
        return try {
            val location = fusedClient
                .getCurrentLocation(Priority.PRIORITY_HIGH_ACCURACY, cancellation.token)
                .await()

            if (location == null) {
                Result.failure(IllegalStateException("Location unavailable. Turn on location services and try again."))
            } else {
                Result.success(
                    Coordinates(
                        latitude = location.latitude,
                        longitude = location.longitude,
                        accuracyMeters = if (location.hasAccuracy()) location.accuracy else null,
                    )
                )
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            Result.failure(e)
        } finally {
            cancellation.cancel()
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/location/LocationViewModel.kt
package com.example.app.location

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface LocationUiState {
    data object Idle : LocationUiState
    data object Loading : LocationUiState
    data class Success(val coordinates: Coordinates) : LocationUiState
    data class Error(val message: String) : LocationUiState
    data class PermissionDenied(val permanentlyDenied: Boolean) : LocationUiState
}

class LocationViewModel(
    private val repository: LocationRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow<LocationUiState>(LocationUiState.Idle)
    val uiState: StateFlow<LocationUiState> = _uiState.asStateFlow()

    private var locationJob: Job? = null

    fun onPermissionResult(granted: Boolean, permanentlyDenied: Boolean) {
        if (granted) {
            refresh()
        } else {
            _uiState.value = LocationUiState.PermissionDenied(permanentlyDenied)
        }
    }

    fun refresh() {
        locationJob?.cancel()
        _uiState.value = LocationUiState.Loading
        locationJob = viewModelScope.launch {
            _uiState.value = repository.currentLocation().fold(
                onSuccess = { LocationUiState.Success(it) },
                onFailure = { LocationUiState.Error(it.message ?: "Unable to get location") },
            )
        }
    }

    companion object {
        val Factory: ViewModelProvider.Factory = viewModelFactory {
            initializer {
                val application = checkNotNull(this[ViewModelProvider.AndroidViewModelFactory.APPLICATION_KEY])
                LocationViewModel(LocationRepository(application))
            }
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/MainActivity.kt
package com.example.app

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.app.ActivityCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.app.location.Coordinates
import com.example.app.location.LocationUiState
import com.example.app.location.LocationViewModel
import com.example.app.location.hasLocationPermission

private val LOCATION_PERMISSIONS = arrayOf(
    Manifest.permission.ACCESS_FINE_LOCATION,
    Manifest.permission.ACCESS_COARSE_LOCATION,
)

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                LocationScreen()
            }
        }
    }
}

@Composable
fun LocationScreen(
    viewModel: LocationViewModel = viewModel(factory = LocationViewModel.Factory),
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val activity = context.findActivity()

    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions(),
    ) { results ->
        val granted = results[Manifest.permission.ACCESS_FINE_LOCATION] == true ||
            results[Manifest.permission.ACCESS_COARSE_LOCATION] == true
        val permanentlyDenied = !granted && activity != null &&
            !ActivityCompat.shouldShowRequestPermissionRationale(activity, Manifest.permission.ACCESS_FINE_LOCATION) &&
            !ActivityCompat.shouldShowRequestPermissionRationale(activity, Manifest.permission.ACCESS_COARSE_LOCATION)
        viewModel.onPermissionResult(granted = granted, permanentlyDenied = permanentlyDenied)
    }

    LaunchedEffect(Unit) {
        if (viewModel.uiState.value is LocationUiState.Idle && context.hasLocationPermission()) {
            viewModel.refresh()
        }
    }

    val onGetLocation: () -> Unit = {
        if (context.hasLocationPermission()) {
            viewModel.refresh()
        } else {
            permissionLauncher.launch(LOCATION_PERMISSIONS)
        }
    }

    Scaffold { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            when (val state = uiState) {
                LocationUiState.Idle -> Text(
                    text = "Tap the button to show your current coordinates.",
                    style = MaterialTheme.typography.bodyLarge,
                    textAlign = TextAlign.Center,
                )

                LocationUiState.Loading -> CircularProgressIndicator()

                is LocationUiState.Success -> CoordinatesContent(state.coordinates)

                is LocationUiState.Error -> Text(
                    text = state.message,
                    style = MaterialTheme.typography.bodyLarge,
                    color = MaterialTheme.colorScheme.error,
                    textAlign = TextAlign.Center,
                )

                is LocationUiState.PermissionDenied -> PermissionDeniedContent(
                    permanentlyDenied = state.permanentlyDenied,
                    onOpenSettings = { context.openAppSettings() },
                )
            }

            Spacer(Modifier.height(24.dp))

            Button(
                onClick = onGetLocation,
                enabled = uiState != LocationUiState.Loading,
            ) {
                Text("Show my location")
            }
        }
    }
}

@Composable
private fun CoordinatesContent(coordinates: Coordinates) {
    Text("Latitude", style = MaterialTheme.typography.labelLarge)
    Text(
        text = "%.6f".format(coordinates.latitude),
        style = MaterialTheme.typography.headlineSmall,
    )
    Spacer(Modifier.height(12.dp))
    Text("Longitude", style = MaterialTheme.typography.labelLarge)
    Text(
        text = "%.6f".format(coordinates.longitude),
        style = MaterialTheme.typography.headlineSmall,
    )
    coordinates.accuracyMeters?.let { accuracy ->
        Spacer(Modifier.height(12.dp))
        Text(
            text = "Accuracy: +/- %.0f m".format(accuracy),
            style = MaterialTheme.typography.bodyMedium,
        )
    }
}

@Composable
private fun PermissionDeniedContent(
    permanentlyDenied: Boolean,
    onOpenSettings: () -> Unit,
) {
    Text(
        text = "Location permission is needed to show your coordinates.",
        style = MaterialTheme.typography.bodyLarge,
        textAlign = TextAlign.Center,
    )
    if (permanentlyDenied) {
        Spacer(Modifier.height(12.dp))
        OutlinedButton(onClick = onOpenSettings) {
            Text("Open app settings")
        }
    }
}

private tailrec fun Context.findActivity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.findActivity()
    else -> null
}

private fun Context.openAppSettings() {
    val intent = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
        Uri.fromParts("package", packageName, null),
    )
    startActivity(intent)
}
```


---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt ModifierMissing] MainActivity.kt:51 This @Composable function emits content but doesn't have a modifier parameter. See https://mrmans0n.github.io/compose-rules/rules/#when-should-i-expose-modifier-parameters for more information.
- [detekt MultipleEmitters] MainActivity.kt:129 Composable functions should only be emitting content into the composition from one source at their top level. See https://mrmans0n.github.io/compose-rules/rules/#do-not-emit-multiple-pieces-of-content
- [detekt MultipleEmitters] MainActivity.kt:151 Composable functions should only be emitting content into the composition from one source at their top level. See https://mrmans0n.github.io/compose-rules/rules/#do-not-emit-multiple-pieces-of-content
- [detekt LongMethod] MainActivity.kt:51 The function LocationScreen is too long (64). The maximum length is 60.
- [detekt TooGenericExceptionCaught] location/LocationRepository.kt:56 The caught exception is too generic. Prefer catching specific exceptions to the case that is currently handled.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
