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

// File: gradle/libs.versions.toml (relevant entries)
```toml
[versions]
agp = "8.5.2"
kotlin = "2.0.20"
coreKtx = "1.13.1"
lifecycle = "2.8.5"
activityCompose = "1.9.2"
composeBom = "2024.09.00"

[libraries]
androidx-core-ktx = { group = "androidx.core", name = "core-ktx", version.ref = "coreKtx" }
androidx-lifecycle-viewmodel-compose = { group = "androidx.lifecycle", name = "lifecycle-viewmodel-compose", version.ref = "lifecycle" }
androidx-lifecycle-runtime-compose = { group = "androidx.lifecycle", name = "lifecycle-runtime-compose", version.ref = "lifecycle" }
androidx-activity-compose = { group = "androidx.activity", name = "activity-compose", version.ref = "activityCompose" }
androidx-compose-bom = { group = "androidx.compose", name = "compose-bom", version.ref = "composeBom" }
androidx-compose-material3 = { group = "androidx.compose.material3", name = "material3" }
androidx-compose-ui = { group = "androidx.compose.ui", name = "ui" }

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }
kotlin-compose = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
```

// File: build.gradle.kts
```kotlin
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.kotlin.android) apply false
    alias(libs.plugins.kotlin.compose) apply false
}
```

// File: app/build.gradle.kts
```kotlin
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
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
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.material3)
}
```

// File: app/src/main/AndroidManifest.xml
```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application
        android:allowBackup="true"
        android:label="Countdown"
        android:supportsRtl="true"
        android:theme="@android:style/Theme.Material.Light.NoActionBar">

        <!-- Rotation is handled by ViewModel survival; the activity may be recreated safely. -->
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

// File: app/src/main/java/com/example/countdown/CountdownViewModel.kt
```kotlin
package com.example.countdown

import android.os.SystemClock
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

enum class TimerStatus { IDLE, RUNNING, PAUSED, FINISHED }

data class CountdownUiState(
    val totalMillis: Long = DEFAULT_DURATION_MILLIS,
    val remainingMillis: Long = DEFAULT_DURATION_MILLIS,
    val status: TimerStatus = TimerStatus.IDLE
) {
    val progress: Float
        get() = if (totalMillis <= 0L) 0f else remainingMillis.toFloat() / totalMillis.toFloat()
}

const val DEFAULT_DURATION_MILLIS: Long = 60_000L

/**
 * Holds the countdown state. The ViewModel survives configuration changes (rotation),
 * so the ticking coroutine is never interrupted. State is also persisted in
 * [SavedStateHandle] so the timer can be restored after process death.
 *
 * Remaining time is computed from a monotonic end-time (elapsedRealtime), so it is
 * accurate regardless of delays in the tick loop.
 */
class CountdownViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    private val _uiState = MutableStateFlow(restoreState())
    val uiState: StateFlow<CountdownUiState> = _uiState.asStateFlow()

    private var tickJob: Job? = null
    private var endElapsedRealtime: Long = 0L

    init {
        if (_uiState.value.status == TimerStatus.RUNNING) {
            // Process death restore: resume from the persisted remaining time.
            startTicking(_uiState.value.remainingMillis)
        }
    }

    fun start() {
        val state = _uiState.value
        when (state.status) {
            TimerStatus.RUNNING -> return
            TimerStatus.FINISHED -> {
                _uiState.update { it.copy(remainingMillis = it.totalMillis) }
                startTicking(_uiState.value.totalMillis)
            }
            else -> startTicking(state.remainingMillis.coerceAtLeast(1L))
        }
    }

    fun pause() {
        if (_uiState.value.status != TimerStatus.RUNNING) return
        tickJob?.cancel()
        tickJob = null
        val remaining = (endElapsedRealtime - SystemClock.elapsedRealtime()).coerceAtLeast(0L)
        publish(_uiState.value.copy(remainingMillis = remaining, status = TimerStatus.PAUSED))
    }

    fun reset() {
        tickJob?.cancel()
        tickJob = null
        val total = _uiState.value.totalMillis
        publish(
            CountdownUiState(
                totalMillis = total,
                remainingMillis = total,
                status = TimerStatus.IDLE
            )
        )
    }

    fun setDuration(seconds: Int) {
        if (_uiState.value.status == TimerStatus.RUNNING) return
        val millis = seconds.coerceIn(1, MAX_SECONDS) * 1_000L
        publish(
            CountdownUiState(
                totalMillis = millis,
                remainingMillis = millis,
                status = TimerStatus.IDLE
            )
        )
    }

    private fun startTicking(fromMillis: Long) {
        tickJob?.cancel()
        endElapsedRealtime = SystemClock.elapsedRealtime() + fromMillis
        publish(_uiState.value.copy(remainingMillis = fromMillis, status = TimerStatus.RUNNING))

        tickJob = viewModelScope.launch {
            while (isActive) {
                val remaining = endElapsedRealtime - SystemClock.elapsedRealtime()
                if (remaining <= 0L) {
                    publish(
                        _uiState.value.copy(
                            remainingMillis = 0L,
                            status = TimerStatus.FINISHED
                        )
                    )
                    break
                }
                publish(_uiState.value.copy(remainingMillis = remaining))
                // Sleep until the next whole-second boundary (or 100 ms max) to limit recomposition.
                val untilNextTick = remaining % TICK_MILLIS
                delay(if (untilNextTick == 0L) TICK_MILLIS else untilNextTick)
            }
        }
    }

    private fun publish(state: CountdownUiState) {
        _uiState.value = state
        savedStateHandle[KEY_TOTAL] = state.totalMillis
        savedStateHandle[KEY_REMAINING] = state.remainingMillis
        savedStateHandle[KEY_STATUS] = state.status.name
    }

    private fun restoreState(): CountdownUiState {
        val total = savedStateHandle.get<Long>(KEY_TOTAL) ?: DEFAULT_DURATION_MILLIS
        val remaining = savedStateHandle.get<Long>(KEY_REMAINING) ?: total
        val status = savedStateHandle.get<String>(KEY_STATUS)
            ?.let { runCatching { TimerStatus.valueOf(it) }.getOrNull() }
            ?: TimerStatus.IDLE
        return CountdownUiState(total, remaining, status)
    }

    override fun onCleared() {
        tickJob?.cancel()
        super.onCleared()
    }

    private companion object {
        const val KEY_TOTAL = "total_millis"
        const val KEY_REMAINING = "remaining_millis"
        const val KEY_STATUS = "status"
        const val TICK_MILLIS = 1_000L
        const val MAX_SECONDS = 24 * 60 * 60
    }
}
```

// File: app/src/main/java/com/example/countdown/MainActivity.kt
```kotlin
package com.example.countdown

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import java.util.Locale

class MainActivity : ComponentActivity() {

    private val viewModel: CountdownViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    val state by viewModel.uiState.collectAsStateWithLifecycle()
                    CountdownScreen(
                        state = state,
                        onStart = viewModel::start,
                        onPause = viewModel::pause,
                        onReset = viewModel::reset
                    )
                }
            }
        }
    }
}

@Composable
fun CountdownScreen(
    state: CountdownUiState,
    onStart: () -> Unit,
    onPause: () -> Unit,
    onReset: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .safeDrawingPadding()
            .verticalScroll(rememberScrollState())
            .padding(24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text(
            text = formatMillis(state.remainingMillis),
            style = MaterialTheme.typography.displayLarge
        )
        Spacer(Modifier.height(24.dp))
        LinearProgressIndicator(
            progress = { state.progress },
            modifier = Modifier.fillMaxWidth()
        )
        Spacer(Modifier.height(32.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            if (state.status == TimerStatus.RUNNING) {
                Button(onClick = onPause) { Text("Pause") }
            } else {
                Button(onClick = onStart) {
                    Text(
                        when (state.status) {
                            TimerStatus.PAUSED -> "Resume"
                            TimerStatus.FINISHED -> "Restart"
                            else -> "Start"
                        }
                    )
                }
            }
            OutlinedButton(
                onClick = onReset,
                enabled = state.status != TimerStatus.IDLE
            ) { Text("Reset") }
        }
        if (state.status == TimerStatus.FINISHED) {
            Spacer(Modifier.height(24.dp))
            Text(
                text = "Time's up!",
                style = MaterialTheme.typography.headlineMedium,
                color = MaterialTheme.colorScheme.error
            )
        }
    }
}

private fun formatMillis(millis: Long): String {
    // Round up so the display shows 00:01 until the very end.
    val totalSeconds = (millis + 999L) / 1_000L
    val hours = totalSeconds / 3_600
    val minutes = (totalSeconds % 3_600) / 60
    val seconds = totalSeconds % 60
    return if (hours > 0) {
        String.format(Locale.getDefault(), "%d:%02d:%02d", hours, minutes, seconds)
    } else {
        String.format(Locale.getDefault(), "%02d:%02d", minutes, seconds)
    }
}
```


---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:113 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:113 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:114 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:115 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:115 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:116 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/CountdownViewModel.kt:89 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
