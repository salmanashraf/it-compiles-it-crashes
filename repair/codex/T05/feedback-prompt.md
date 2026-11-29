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

rootProject.name = "CurrentCoordinates"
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

```kotlin
// File: app/build.gradle.kts
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.coordinates"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.coordinates"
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
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.4")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.8.4")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-play-services:1.8.1")
    implementation("com.google.android.gms:play-services-location:21.3.0")
}
```

```xml
<!-- File: app/src/main/AndroidManifest.xml -->
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />

    <application
        android:allowBackup="false"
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
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">Current coordinates</string>
    <string name="intro">Allow location access to display your current coordinates. Approximate location is supported.</string>
    <string name="get_location">Get current coordinates</string>
    <string name="loading">Finding your location…</string>
    <string name="permission_denied">Location access was denied. Try again or enable it in app settings.</string>
    <string name="permission_rationale">Location access is needed to display your coordinates. You can choose approximate or precise location.</string>
    <string name="permission_title">Allow location access</string>
    <string name="continue_label">Continue</string>
    <string name="cancel">Cancel</string>
    <string name="app_settings">App settings</string>
    <string name="location_settings">Location settings</string>
    <string name="location_disabled">Location is turned off. Enable it in location settings, then try again.</string>
    <string name="location_unavailable">A current location could not be found. Move somewhere with a clearer signal and try again.</string>
    <string name="location_error">Unable to retrieve your location. Check location settings and Google Play services, then try again.</string>
    <string name="precise">Precise permission</string>
    <string name="approximate">Approximate permission</string>
    <string name="coordinates">Latitude: %1$.6f\nLongitude: %2$.6f\nAccuracy: ±%3$.0f m\n%4$s</string>
</resources>
```

```kotlin
// File: app/src/main/java/com/example/coordinates/MainViewModel.kt
package com.example.coordinates

import android.Manifest
import android.app.Application
import android.content.pm.PackageManager
import android.location.LocationManager
import androidx.annotation.StringRes
import androidx.core.content.ContextCompat
import androidx.core.location.LocationManagerCompat
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.Granularity
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.TimeoutCancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.tasks.await
import kotlinx.coroutines.withTimeout

data class Coordinates(
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Float,
    val precisePermission: Boolean
)

data class LocationUiState(
    val loading: Boolean = false,
    val coordinates: Coordinates? = null,
    @StringRes val message: Int = R.string.intro
)

class MainViewModel(application: Application) : AndroidViewModel(application) {
    private val context = application.applicationContext
    private val client = LocationServices.getFusedLocationProviderClient(context)
    private val locationManager =
        context.getSystemService(LocationManager::class.java)

    private val mutableState = MutableStateFlow(LocationUiState())
    val state = mutableState.asStateFlow()

    private var requestJob: Job? = null

    fun hasLocationPermission(): Boolean =
        granted(Manifest.permission.ACCESS_COARSE_LOCATION) ||
            granted(Manifest.permission.ACCESS_FINE_LOCATION)

    private fun granted(permission: String): Boolean =
        ContextCompat.checkSelfPermission(context, permission) ==
            PackageManager.PERMISSION_GRANTED

    fun synchronizePermission() {
        val coordinates = mutableState.value.coordinates
        val fineGranted = granted(Manifest.permission.ACCESS_FINE_LOCATION)
        if (!hasLocationPermission() ||
            (coordinates?.precisePermission == true && !fineGranted)
        ) {
            cancelRequest()
            mutableState.value = LocationUiState()
        }
    }

    fun permissionDenied() {
        cancelRequest()
        mutableState.value = LocationUiState(message = R.string.permission_denied)
    }

    // https://developer.android.com/develop/sensors-and-location/location/permissions
    // https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient
    fun requestLocation() {
        if (requestJob?.isActive == true) return

        if (!hasLocationPermission()) {
            permissionDenied()
            return
        }

        if (!LocationManagerCompat.isLocationEnabled(locationManager)) {
            mutableState.value = LocationUiState(message = R.string.location_disabled)
            return
        }

        requestJob = viewModelScope.launch {
            mutableState.value = LocationUiState(
                loading = true,
                message = R.string.loading
            )
            val cancellationSource = CancellationTokenSource()

            try {
                val precise = granted(Manifest.permission.ACCESS_FINE_LOCATION)
                val request = CurrentLocationRequest.Builder()
                    .setPriority(
                        if (precise) Priority.PRIORITY_HIGH_ACCURACY
                        else Priority.PRIORITY_BALANCED_POWER_ACCURACY
                    )
                    .setGranularity(Granularity.GRANULARITY_PERMISSION_LEVEL)
                    .setMaxUpdateAgeMillis(0)
                    .setDurationMillis(20_000)
                    .build()

                val location = withTimeout(25_000) {
                    client.getCurrentLocation(request, cancellationSource.token)
                        .await(cancellationSource)
                }

                mutableState.value = if (location == null) {
                    LocationUiState(message = R.string.location_unavailable)
                } else {
                    LocationUiState(
                        coordinates = Coordinates(
                            latitude = location.latitude,
                            longitude = location.longitude,
                            accuracyMeters = location.accuracy,
                            precisePermission = precise
                        )
                    )
                }
            } catch (_: TimeoutCancellationException) {
                mutableState.value =
                    LocationUiState(message = R.string.location_unavailable)
            } catch (exception: CancellationException) {
                throw exception
            } catch (_: SecurityException) {
                mutableState.value =
                    LocationUiState(message = R.string.permission_denied)
            } catch (_: Exception) {
                mutableState.value =
                    LocationUiState(message = R.string.location_error)
            } finally {
                cancellationSource.cancel()
                if (mutableState.value.loading) {
                    mutableState.value = LocationUiState()
                }
            }
        }
    }

    fun cancelRequest() {
        requestJob?.cancel()
        requestJob = null
        if (mutableState.value.loading) {
            mutableState.value = LocationUiState()
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/coordinates/MainActivity.kt
package com.example.coordinates

import android.Manifest
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.core.view.ViewCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    private val viewModel: MainViewModel by viewModels()

    private lateinit var status: TextView
    private lateinit var progress: ProgressBar
    private lateinit var locateButton: Button

    private var rationaleDialog: AlertDialog? = null

    private val permissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) {
        if (viewModel.hasLocationPermission()) {
            viewModel.requestLocation()
        } else {
            viewModel.permissionDenied()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        buildContent()

        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.state.collect { state ->
                    progress.visibility = if (state.loading) View.VISIBLE else View.GONE
                    locateButton.isEnabled = !state.loading

                    val coordinates = state.coordinates
                    status.text = if (coordinates == null) {
                        getString(state.message)
                    } else {
                        getString(
                            R.string.coordinates,
                            coordinates.latitude,
                            coordinates.longitude,
                            coordinates.accuracyMeters,
                            getString(
                                if (coordinates.precisePermission) R.string.precise
                                else R.string.approximate
                            )
                        )
                    }
                }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        viewModel.synchronizePermission()
    }

    override fun onStop() {
        viewModel.cancelRequest()
        super.onStop()
    }

    override fun onDestroy() {
        rationaleDialog?.dismiss()
        super.onDestroy()
    }

    private fun buildContent() {
        val padding = (24 * resources.displayMetrics.density).toInt()

        status = TextView(this).apply {
            textSize = 20f
            setTextIsSelectable(true)
            ViewCompat.setAccessibilityLiveRegion(
                this,
                ViewCompat.ACCESSIBILITY_LIVE_REGION_POLITE
            )
        }

        progress = ProgressBar(this).apply {
            visibility = View.GONE
        }

        locateButton = Button(this).apply {
            setText(R.string.get_location)
            setOnClickListener { requestCoordinates() }
        }

        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(padding, padding, padding, padding)

            addView(
                status,
                LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT
                )
            )
            addView(progress)
            addView(locateButton)
            addView(Button(this@MainActivity).apply {
                setText(R.string.app_settings)
                setOnClickListener {
                    startActivity(
                        Intent(
                            Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                            Uri.fromParts("package", packageName, null)
                        )
                    )
                }
            })
            addView(Button(this@MainActivity).apply {
                setText(R.string.location_settings)
                setOnClickListener {
                    startActivity(Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS))
                }
            })
        }

        setContentView(ScrollView(this).apply { addView(content) })
    }

    private fun requestCoordinates() {
        if (viewModel.hasLocationPermission()) {
            viewModel.requestLocation()
            return
        }

        val needsRationale =
            shouldShowRequestPermissionRationale(Manifest.permission.ACCESS_COARSE_LOCATION) ||
                shouldShowRequestPermissionRationale(Manifest.permission.ACCESS_FINE_LOCATION)

        if (needsRationale) {
            if (rationaleDialog?.isShowing == true) return

            rationaleDialog = AlertDialog.Builder(this)
                .setTitle(R.string.permission_title)
                .setMessage(R.string.permission_rationale)
                .setPositiveButton(R.string.continue_label) { _, _ ->
                    launchPermissions()
                }
                .setNegativeButton(R.string.cancel, null)
                .show()
        } else {
            launchPermissions()
        }
    }

    private fun launchPermissions() {
        permissionLauncher.launch(
            arrayOf(
                Manifest.permission.ACCESS_COARSE_LOCATION,
                Manifest.permission.ACCESS_FINE_LOCATION
            )
        )
    }
}
```

---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [lint InvalidFragmentVersionForActivityResult] src/main/java/com/example/coordinates/MainActivity.kt:34 Upgrade Fragment version to at least 1.3.0.
- [lint DataExtractionRules] src/main/AndroidManifest.xml:8 The attribute `android:allowBackup` is deprecated from Android 12 and higher and may be removed in future versions. Consider adding the attribute `android:dataExtractionRules` specifying an `@xml` res
- [lint StaticFieldLeak] src/main/java/com/example/coordinates/MainViewModel.kt:40 This field leaks a context object
- [detekt LongMethod] src/main/java/com/example/coordinates/MainViewModel.kt:76 The function requestLocation is too long (62). The maximum length is 60.
- [detekt ReturnCount] src/main/java/com/example/coordinates/MainViewModel.kt:76 Function requestLocation has 3 return statements which exceeds the limit of 2.
- [detekt MagicNumber] src/main/java/com/example/coordinates/MainViewModel.kt:105 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/coordinates/MainViewModel.kt:108 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/coordinates/MainActivity.kt:90 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/coordinates/MainActivity.kt:93 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
