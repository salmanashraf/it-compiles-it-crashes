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

// File: app/build.gradle.kts
```kotlin
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.locationdemo"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.locationdemo"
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
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.1")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.4")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.4")

    implementation(platform("androidx.compose:compose-bom:2024.06.00"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui-tooling-preview")
    debugImplementation("androidx.compose.ui:ui-tooling")

    implementation("com.google.android.gms:play-services-location:21.3.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-play-services:1.8.1")
}
```

// File: app/src/main/AndroidManifest.xml
```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />

    <application
        android:allowBackup="true"
        android:label="Location Demo"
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

// File: app/src/main/java/com/example/locationdemo/LocationRepository.kt
```kotlin
package com.example.locationdemo

import android.annotation.SuppressLint
import android.content.Context
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

data class Coordinates(
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Float
)

class LocationRepository(context: Context) {

    private val client: FusedLocationProviderClient =
        LocationServices.getFusedLocationProviderClient(context.applicationContext)

    /**
     * Caller must hold ACCESS_COARSE_LOCATION or ACCESS_FINE_LOCATION.
     * Returns null when no location could be determined.
     */
    @SuppressLint("MissingPermission")
    suspend fun getCurrentCoordinates(highAccuracy: Boolean): Coordinates? =
        withContext(Dispatchers.Main.immediate) {
            val priority = if (highAccuracy) {
                Priority.PRIORITY_HIGH_ACCURACY
            } else {
                Priority.PRIORITY_BALANCED_POWER_ACCURACY
            }
            val cts = CancellationTokenSource()
            suspendCancellableCoroutine { cont ->
                cont.invokeOnCancellation { cts.cancel() }
                client.getCurrentLocation(priority, cts.token)
                    .addOnSuccessListener { location ->
                        cont.resume(
                            location?.let {
                                Coordinates(it.latitude, it.longitude, it.accuracy)
                            }
                        )
                    }
                    .addOnFailureListener { cont.resumeWithException(it) }
                    .addOnCanceledListener { cont.cancel() }
            }
        }
}
```

// File: app/src/main/java/com/example/locationdemo/LocationViewModel.kt
```kotlin
package com.example.locationdemo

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
    data object Idle : LocationUiState
    data object Loading : LocationUiState
    data class Success(val coordinates: Coordinates) : LocationUiState
    data object PermissionDenied : LocationUiState
    data object PermissionPermanentlyDenied : LocationUiState
    data object LocationUnavailable : LocationUiState
    data class Error(val message: String) : LocationUiState
}

class LocationViewModel(application: Application) : AndroidViewModel(application) {

    private val repository = LocationRepository(application)

    private val _uiState = MutableStateFlow<LocationUiState>(LocationUiState.Idle)
    val uiState: StateFlow<LocationUiState> = _uiState.asStateFlow()

    private var fetchJob: Job? = null

    fun onPermissionResult(fineGranted: Boolean, coarseGranted: Boolean, shouldShowRationale: Boolean) {
        when {
            fineGranted || coarseGranted -> fetchLocation(highAccuracy = fineGranted)
            shouldShowRationale -> _uiState.update { LocationUiState.PermissionDenied }
            else -> _uiState.update { LocationUiState.PermissionPermanentlyDenied }
        }
    }

    fun fetchLocation(highAccuracy: Boolean) {
        fetchJob?.cancel()
        _uiState.value = LocationUiState.Loading
        fetchJob = viewModelScope.launch {
            try {
                val coordinates = repository.getCurrentCoordinates(highAccuracy)
                _uiState.value = if (coordinates != null) {
                    LocationUiState.Success(coordinates)
                } else {
                    LocationUiState.LocationUnavailable
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: SecurityException) {
                _uiState.value = LocationUiState.PermissionDenied
            } catch (e: Exception) {
                _uiState.value = LocationUiState.Error(e.localizedMessage ?: "Unknown error")
            }
        }
    }
}
```

// File: app/src/main/java/com/example/locationdemo/MainActivity.kt
```kotlin
package com.example.locationdemo

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle

class MainActivity : ComponentActivity() {

    private val viewModel: LocationViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    LocationScreen(viewModel)
                }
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

private fun Context.isGranted(permission: String): Boolean =
    ContextCompat.checkSelfPermission(this, permission) == PackageManager.PERMISSION_GRANTED

@Composable
fun LocationScreen(viewModel: LocationViewModel) {
    val context = LocalContext.current
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { result ->
        val fine = result[Manifest.permission.ACCESS_FINE_LOCATION] == true
        val coarse = result[Manifest.permission.ACCESS_COARSE_LOCATION] == true
        val activity = context.findActivity()
        val rationale = activity != null && (
            ActivityCompat.shouldShowRequestPermissionRationale(
                activity, Manifest.permission.ACCESS_FINE_LOCATION
            ) || ActivityCompat.shouldShowRequestPermissionRationale(
                activity, Manifest.permission.ACCESS_COARSE_LOCATION
            )
            )
        viewModel.onPermissionResult(fine, coarse, rationale)
    }

    val requestLocation = {
        val fine = context.isGranted(Manifest.permission.ACCESS_FINE_LOCATION)
        val coarse = context.isGranted(Manifest.permission.ACCESS_COARSE_LOCATION)
        if (fine || coarse) {
            viewModel.fetchLocation(highAccuracy = fine)
        } else {
            launcher.launch(
                arrayOf(
                    Manifest.permission.ACCESS_FINE_LOCATION,
                    Manifest.permission.ACCESS_COARSE_LOCATION
                )
            )
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        when (val s = state) {
            LocationUiState.Idle -> {
                Text("Tap the button to show your current coordinates.", textAlign = TextAlign.Center)
                Button(onClick = { requestLocation() }) { Text("Get my location") }
            }

            LocationUiState.Loading -> {
                CircularProgressIndicator()
                Text("Getting location...")
            }

            is LocationUiState.Success -> {
                Text("Latitude: %.6f".format(s.coordinates.latitude))
                Text("Longitude: %.6f".format(s.coordinates.longitude))
                Text("Accuracy: %.0f m".format(s.coordinates.accuracyMeters))
                Button(onClick = { requestLocation() }) { Text("Refresh") }
            }

            LocationUiState.PermissionDenied -> {
                Text(
                    "Location permission is needed to show your coordinates.",
                    textAlign = TextAlign.Center
                )
                Button(onClick = { requestLocation() }) { Text("Grant permission") }
            }

            LocationUiState.PermissionPermanentlyDenied -> {
                Text(
                    "Location permission was denied. Enable it in app settings.",
                    textAlign = TextAlign.Center
                )
                Button(onClick = {
                    context.startActivity(
                        Intent(
                            Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                            Uri.fromParts("package", context.packageName, null)
                        ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    )
                }) { Text("Open settings") }
            }

            LocationUiState.LocationUnavailable -> {
                Text(
                    "Location is unavailable. Make sure location services are turned on.",
                    textAlign = TextAlign.Center
                )
                Button(onClick = { requestLocation() }) { Text("Try again") }
            }

            is LocationUiState.Error -> {
                Text("Error: ${s.message}", textAlign = TextAlign.Center)
                Button(onClick = { requestLocation() }) { Text("Try again") }
            }
        }
    }
}
```


---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt ModifierMissing] src/main/java/com/example/locationdemo/MainActivity.kt:66 This @Composable function emits content but doesn't have a modifier parameter. See https://mrmans0n.github.io/compose-rules/rules/#when-should-i-expose-modifier-parameters for more information.
- [detekt LongMethod] src/main/java/com/example/locationdemo/MainActivity.kt:66 The function LocationScreen is too long (89). The maximum length is 60.
- [detekt TooGenericExceptionCaught] src/main/java/com/example/locationdemo/LocationViewModel.kt:56 The caught exception is too generic. Prefer catching specific exceptions to the case that is currently handled.
- [detekt SwallowedException] src/main/java/com/example/locationdemo/LocationViewModel.kt:54 The caught exception is swallowed. The original exception could be lost.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
