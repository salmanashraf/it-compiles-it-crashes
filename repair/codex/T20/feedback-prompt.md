You are an Android developer. Write production-ready Kotlin code for the task below.

Task: A countdown timer that keeps running when the screen rotates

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

rootProject.name = "RotationCountdown"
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
# File: gradle/wrapper/gradle-wrapper.properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.7-bin.zip
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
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
    namespace = "com.example.countdown"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.countdown"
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
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.8.7")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
}
```

```xml
<!-- File: app/src/main/AndroidManifest.xml -->
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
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
    <string name="app_name">Countdown</string>
    <string name="start">Start</string>
    <string name="pause">Pause</string>
    <string name="resume">Resume</string>
    <string name="restart">Restart</string>
    <string name="reset">Reset</string>
    <string name="ready">Ready</string>
    <string name="running">Running</string>
    <string name="paused">Paused</string>
    <string name="finished">Finished</string>
    <string name="time_format">%1$02d:%2$02d</string>
</resources>
```

```xml
<!-- File: app/src/main/res/layout/activity_main.xml -->
<?xml version="1.0" encoding="utf-8"?>
<ScrollView xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:fillViewport="true">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:gravity="center"
        android:orientation="vertical"
        android:padding="24dp">

        <TextView
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginBottom="24dp"
            android:accessibilityHeading="true"
            android:text="@string/app_name"
            android:textSize="24sp" />

        <TextView
            android:id="@+id/time"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:fontFamily="monospace"
            android:textSize="56sp" />

        <TextView
            android:id="@+id/status"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginTop="8dp"
            android:accessibilityLiveRegion="polite"
            android:textSize="18sp" />

        <Button
            android:id="@+id/toggle"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginTop="24dp"
            android:minHeight="48dp"
            android:text="@string/start" />

        <Button
            android:id="@+id/reset"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:minHeight="48dp"
            android:text="@string/reset" />
    </LinearLayout>
</ScrollView>
```

```kotlin
// File: app/src/main/java/com/example/countdown/CountdownViewModel.kt
package com.example.countdown

import android.os.SystemClock
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

enum class TimerStatus {
    READY,
    RUNNING,
    PAUSED,
    FINISHED
}

data class CountdownUiState(
    val remainingMillis: Long,
    val status: TimerStatus
) {
    val remainingSeconds: Long
        get() = (remainingMillis + 999L) / 1_000L
}

class CountdownViewModel : ViewModel() {

    private val mutableState = MutableStateFlow(
        CountdownUiState(DURATION_MILLIS, TimerStatus.READY)
    )
    val state: StateFlow<CountdownUiState> = mutableState.asStateFlow()

    private var deadlineMillis = 0L
    private var ticker: Job? = null

    fun toggle() {
        when (mutableState.value.status) {
            TimerStatus.RUNNING -> pause()
            TimerStatus.READY,
            TimerStatus.PAUSED,
            TimerStatus.FINISHED -> start()
        }
    }

    fun reset() {
        ticker?.cancel()
        ticker = null
        deadlineMillis = 0L
        mutableState.value = CountdownUiState(
            DURATION_MILLIS,
            TimerStatus.READY
        )
    }

    private fun start() {
        if (mutableState.value.status == TimerStatus.RUNNING) return

        val remaining = mutableState.value.remainingMillis
            .takeIf { it > 0L }
            ?: DURATION_MILLIS

        deadlineMillis = SystemClock.elapsedRealtime() + remaining
        mutableState.value = CountdownUiState(remaining, TimerStatus.RUNNING)

        ticker?.cancel()
        ticker = viewModelScope.launch {
            while (true) {
                val currentRemaining = remainingAtCurrentTime()
                mutableState.value = CountdownUiState(
                    remainingMillis = currentRemaining,
                    status = if (currentRemaining == 0L) {
                        TimerStatus.FINISHED
                    } else {
                        TimerStatus.RUNNING
                    }
                )

                if (currentRemaining == 0L) break

                delay(minOf(UPDATE_INTERVAL_MILLIS, currentRemaining))
            }
        }
    }

    private fun pause() {
        val remaining = remainingAtCurrentTime()
        ticker?.cancel()
        ticker = null

        mutableState.value = CountdownUiState(
            remainingMillis = remaining,
            status = if (remaining == 0L) {
                TimerStatus.FINISHED
            } else {
                TimerStatus.PAUSED
            }
        )
    }

    private fun remainingAtCurrentTime(): Long =
        (deadlineMillis - SystemClock.elapsedRealtime()).coerceAtLeast(0L)

    private companion object {
        const val DURATION_MILLIS = 60_000L
        const val UPDATE_INTERVAL_MILLIS = 100L
    }
}
```

```kotlin
// File: app/src/main/java/com/example/countdown/MainActivity.kt
package com.example.countdown

import android.os.Bundle
import android.widget.Button
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {

    private val viewModel: CountdownViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        val time = findViewById<TextView>(R.id.time)
        val status = findViewById<TextView>(R.id.status)
        val toggle = findViewById<Button>(R.id.toggle)
        val reset = findViewById<Button>(R.id.reset)

        toggle.setOnClickListener { viewModel.toggle() }
        reset.setOnClickListener { viewModel.reset() }

        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.state
                    .map { it.remainingSeconds to it.status }
                    .distinctUntilChanged()
                    .collect { (seconds, timerStatus) ->
                        time.text = getString(
                            R.string.time_format,
                            seconds / 60L,
                            seconds % 60L
                        )

                        status.setText(
                            when (timerStatus) {
                                TimerStatus.READY -> R.string.ready
                                TimerStatus.RUNNING -> R.string.running
                                TimerStatus.PAUSED -> R.string.paused
                                TimerStatus.FINISHED -> R.string.finished
                            }
                        )

                        toggle.setText(
                            when (timerStatus) {
                                TimerStatus.READY -> R.string.start
                                TimerStatus.RUNNING -> R.string.pause
                                TimerStatus.PAUSED -> R.string.resume
                                TimerStatus.FINISHED -> R.string.restart
                            }
                        )

                        reset.isEnabled = timerStatus != TimerStatus.READY
                    }
            }
        }
    }
}
```

---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [lint UnusedAttribute] src/main/res/layout/activity_main.xml:18 Attribute `accessibilityHeading` is only used in API level 28 and higher (current min is 24)
- [lint DataExtractionRules] src/main/AndroidManifest.xml:4 The attribute `android:allowBackup` is deprecated from Android 12 and higher and may be removed in future versions. Consider adding the attribute `android:dataExtractionRules` specifying an `@xml` res
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:39 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:40 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/CountdownViewModel.kt:25 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/CountdownViewModel.kt:25 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
