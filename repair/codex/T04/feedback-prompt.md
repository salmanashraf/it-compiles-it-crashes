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

rootProject.name = "CameraPhoto"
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
    namespace = "com.example.cameraphoto"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.cameraphoto"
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

    buildFeatures {
        viewBinding = true
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-ktx:1.9.0")
    implementation("io.coil-kt:coil:2.6.0")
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
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="photos"
        path="photos/" />
</paths>
```

```xml
<!-- File: app/src/main/res/layout/activity_main.xml -->
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="24dp">

    <ImageView
        android:id="@+id/photo"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:contentDescription="@string/photo_description"
        android:scaleType="fitCenter" />

    <TextView
        android:id="@+id/status"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginVertical="16dp"
        android:accessibilityLiveRegion="polite"
        android:gravity="center"
        android:text="@string/no_photo" />

    <Button
        android:id="@+id/takePhoto"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="@string/take_photo" />

</LinearLayout>
```

```xml
<!-- File: app/src/main/res/values/strings.xml -->
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">Camera Photo</string>
    <string name="take_photo">Take photo</string>
    <string name="photo_description">Captured photo</string>
    <string name="no_photo">No photo yet</string>
    <string name="photo_ready">Photo captured</string>
    <string name="camera_open">Waiting for camera…</string>
    <string name="permission_pending">Waiting for camera permission…</string>
    <string name="capture_cancelled">Photo capture cancelled</string>
    <string name="capture_failed">Could not capture the photo. Please try again.</string>
    <string name="display_failed">Could not display the photo.</string>
    <string name="camera_unavailable">No camera app is available.</string>
    <string name="camera_permission_title">Camera permission</string>
    <string name="camera_permission_reason">Allow camera access to take a photo.</string>
    <string name="camera_permission_denied">Camera permission was denied. You can try again.</string>
    <string name="camera_permission_settings">Camera permission is disabled. Enable it in the app’s permission settings to take a photo.</string>
    <string name="continue_action">Continue</string>
    <string name="open_settings">Open settings</string>
    <string name="cancel">Cancel</string>
    <string name="settings_unavailable">Could not open app settings.</string>
</resources>
```

```kotlin
// File: app/src/main/java/com/example/cameraphoto/MainActivity.kt
package com.example.cameraphoto

import android.Manifest
import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import coil.load
import com.example.cameraphoto.databinding.ActivityMainBinding
import java.io.File
import java.io.IOException

// https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts
class MainActivity : ComponentActivity() {

    private lateinit var binding: ActivityMainBinding

    private val preferences by lazy {
        getSharedPreferences("camera_state", Context.MODE_PRIVATE)
    }

    private var pendingName: String? = null
    private var permissionPending = false
    private var dialog: AlertDialog? = null

    private val takePicture = registerForActivityResult(
        object : ActivityResultContracts.TakePicture() {
            override fun createIntent(context: Context, input: Uri): Intent =
                super.createIntent(context, input).apply {
                    addFlags(
                        Intent.FLAG_GRANT_READ_URI_PERMISSION or
                            Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                    )
                    clipData = ClipData.newRawUri("Captured photo", input)
                }
        }
    ) { success ->
        val file = pendingName?.let(::photoFile)
        pendingName = null

        if (success && file != null && file.isFile && file.length() > 0L) {
            val previous = preferences.getString(KEY_PHOTO, null)
            preferences.edit().putString(KEY_PHOTO, file.name).apply()
            displayPhoto(file)

            if (previous != null && previous != file.name) {
                photoFile(previous)?.delete()
            }
        } else {
            file?.delete()
            binding.status.setText(
                if (success) R.string.capture_failed else R.string.capture_cancelled
            )
        }

        updateButton()
    }

    private val requestPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        permissionPending = false
        updateButton()

        if (granted) {
            launchCamera()
        } else if (shouldShowRequestPermissionRationale(Manifest.permission.CAMERA)) {
            binding.status.setText(R.string.camera_permission_denied)
        } else {
            showSettingsDialog()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        pendingName = savedInstanceState?.getString(KEY_PENDING)
        permissionPending = savedInstanceState?.getBoolean(KEY_PERMISSION_PENDING) ?: false

        preferences.getString(KEY_PHOTO, null)
            ?.let(::photoFile)
            ?.takeIf { it.isFile && it.length() > 0L }
            ?.let(::displayPhoto)

        binding.takePhoto.setOnClickListener {
            if (pendingName == null && !permissionPending) {
                ensureCameraPermission()
            }
        }

        updateButton()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString(KEY_PENDING, pendingName)
        outState.putBoolean(KEY_PERMISSION_PENDING, permissionPending)
        super.onSaveInstanceState(outState)
    }

    override fun onDestroy() {
        dialog?.dismiss()
        dialog = null
        super.onDestroy()
    }

    private fun ensureCameraPermission() {
        when {
            ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.CAMERA
            ) == PackageManager.PERMISSION_GRANTED -> launchCamera()

            shouldShowRequestPermissionRationale(Manifest.permission.CAMERA) -> {
                dialog = AlertDialog.Builder(this)
                    .setTitle(R.string.camera_permission_title)
                    .setMessage(R.string.camera_permission_reason)
                    .setPositiveButton(R.string.continue_action) { _, _ ->
                        launchPermissionRequest()
                    }
                    .setNegativeButton(R.string.cancel, null)
                    .show()
            }

            else -> launchPermissionRequest()
        }
    }

    private fun launchPermissionRequest() {
        permissionPending = true
        updateButton()
        requestPermission.launch(Manifest.permission.CAMERA)
    }

    private fun showSettingsDialog() {
        binding.status.setText(R.string.camera_permission_settings)
        dialog = AlertDialog.Builder(this)
            .setTitle(R.string.camera_permission_title)
            .setMessage(R.string.camera_permission_settings)
            .setPositiveButton(R.string.open_settings) { _, _ ->
                try {
                    startActivity(
                        Intent(
                            Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                            Uri.fromParts("package", packageName, null)
                        )
                    )
                } catch (_: ActivityNotFoundException) {
                    binding.status.setText(R.string.settings_unavailable)
                }
            }
            .setNegativeButton(R.string.cancel, null)
            .show()
    }

    private fun launchCamera() {
        if (pendingName != null) return

        var output: File? = null

        try {
            val directory = File(filesDir, PHOTO_DIRECTORY)
            if (!directory.isDirectory && !directory.mkdirs()) {
                throw IOException("Unable to create photo directory")
            }

            output = File.createTempFile("photo_", ".jpg", directory)
            val uri = FileProvider.getUriForFile(
                this,
                "$packageName.fileprovider",
                output
            )

            pendingName = output.name
            updateButton()
            takePicture.launch(uri)
        } catch (_: ActivityNotFoundException) {
            captureLaunchFailed(output, R.string.camera_unavailable)
        } catch (_: SecurityException) {
            captureLaunchFailed(output, R.string.camera_permission_reason)
        } catch (_: IOException) {
            captureLaunchFailed(output, R.string.capture_failed)
        } catch (_: IllegalArgumentException) {
            captureLaunchFailed(output, R.string.capture_failed)
        }
    }

    private fun captureLaunchFailed(output: File?, message: Int) {
        output?.delete()
        pendingName = null
        binding.status.setText(message)
        updateButton()
    }

    private fun displayPhoto(file: File) {
        binding.status.setText(R.string.photo_ready)
        binding.photo.load(file) {
            crossfade(true)
            listener(
                onError = { _, _ ->
                    binding.status.setText(R.string.display_failed)
                }
            )
        }
    }

    private fun updateButton() {
        binding.takePhoto.isEnabled = pendingName == null && !permissionPending
        when {
            pendingName != null -> binding.status.setText(R.string.camera_open)
            permissionPending -> binding.status.setText(R.string.permission_pending)
        }
    }

    private fun photoFile(name: String): File? {
        if (!PHOTO_NAME.matches(name)) return null
        return File(File(filesDir, PHOTO_DIRECTORY), name)
    }

    private companion object {
        const val PHOTO_DIRECTORY = "photos"
        const val KEY_PHOTO = "last_photo"
        const val KEY_PENDING = "pending_photo"
        const val KEY_PERMISSION_PENDING = "permission_pending"
        val PHOTO_NAME = Regex("photo_[a-zA-Z0-9_-]+\\.jpg")
    }
}
```

---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [lint DataExtractionRules] src/main/AndroidManifest.xml:11 The attribute `android:allowBackup` is deprecated from Android 12 and higher and may be removed in future versions. Consider adding the attribute `android:dataExtractionRules` specifying an `@xml` res
- [lint UseKtx] src/main/java/com/example/cameraphoto/MainActivity.kt:52 Use the KTX extension function `SharedPreferences.edit` instead?
- [detekt TooManyFunctions] src/main/java/com/example/cameraphoto/MainActivity.kt:23 Class 'MainActivity' with '11' functions detected. Defined threshold inside classes is set to '11'
- [detekt ComplexCondition] src/main/java/com/example/cameraphoto/MainActivity.kt:50 This condition is too complex (4). Defined complexity threshold for conditions is set to '4'

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
