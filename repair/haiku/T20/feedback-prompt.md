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

// File: build.gradle.kts
plugins {
    id("com.android.application") version "8.7.3" apply false
    id("org.jetbrains.kotlin.android") version "2.0.21" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.0.21" apply false
}

// File: app/build.gradle.kts
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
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

    buildFeatures {
        compose = true
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }
}

kotlin {
    jvmToolchain(17)
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.12.01")
    implementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    debugImplementation("androidx.compose.ui:ui-tooling")

    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-savedstate:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
}

<!-- File: app/src/main/AndroidManifest.xml -->
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application
        android:allowBackup="true"
        android:label="Countdown"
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

// File: app/src/main/java/com/example/countdown/CountdownViewModel.kt
package com.example.countdown

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

private const val DEFAULT_DURATION_MILLIS = 60_000L
private const val TICK_MILLIS = 100L
private const val KEY_TOTAL = "total_millis"
private const val KEY_REMAINING = "remaining_millis"
private const val KEY_END_AT = "end_at_millis"

data class CountdownUiState(
    val totalMillis: Long = DEFAULT_DURATION_MILLIS,
    val remainingMillis: Long = DEFAULT_DURATION_MILLIS,
    val isRunning: Boolean = false,
    val isFinished: Boolean = false
)

class CountdownViewModel(
    private val savedState: SavedStateHandle
) : ViewModel() {

    private val _uiState = MutableStateFlow(CountdownUiState())
    val uiState: StateFlow<CountdownUiState> = _uiState.asStateFlow()

    /** Wall-clock time (epoch ms) at which the running countdown reaches zero, or null when not running. */
    private var endAtMillis: Long? = null
    private var tickerJob: Job? = null

    init {
        val total = savedState.get<Long>(KEY_TOTAL) ?: DEFAULT_DURATION_MILLIS
        val storedEnd = savedState.get<Long>(KEY_END_AT)
        val remaining = if (storedEnd != null) {
            (storedEnd - System.currentTimeMillis()).coerceIn(0L, total)
        } else {
            savedState.get<Long>(KEY_REMAINING) ?: total
        }
        _uiState.value = CountdownUiState(
            totalMillis = total,
            remainingMillis = remaining,
            isRunning = false,
            isFinished = remaining == 0L
        )
        if (storedEnd != null) {
            if (remaining > 0L) {
                endAtMillis = storedEnd
                launchTicker()
            } else {
                persist()
            }
        }
    }

    fun start() {
        val state = _uiState.value
        if (state.isRunning || state.remainingMillis <= 0L) return
        endAtMillis = System.currentTimeMillis() + state.remainingMillis
        persist()
        launchTicker()
    }

    fun pause() {
        if (!_uiState.value.isRunning) return
        val remaining = remainingNow()
        tickerJob?.cancel()
        endAtMillis = null
        _uiState.update { it.copy(remainingMillis = remaining, isRunning = false) }
        persist()
    }

    fun reset() {
        tickerJob?.cancel()
        endAtMillis = null
        _uiState.update {
            it.copy(remainingMillis = it.totalMillis, isRunning = false, isFinished = false)
        }
        persist()
    }

    fun setDuration(millis: Long) {
        if (_uiState.value.isRunning || millis <= 0L) return
        _uiState.value = CountdownUiState(totalMillis = millis, remainingMillis = millis)
        persist()
    }

    private fun launchTicker() {
        tickerJob?.cancel()
        _uiState.update { it.copy(isRunning = true, isFinished = false) }
        tickerJob = viewModelScope.launch {
            while (isActive) {
                val remaining = remainingNow()
                _uiState.update { it.copy(remainingMillis = remaining) }
                if (remaining == 0L) {
                    endAtMillis = null
                    _uiState.update { it.copy(isRunning = false, isFinished = true) }
                    persist()
                    break
                }
                delay(TICK_MILLIS)
            }
        }
    }

    private fun remainingNow(): Long {
        val endAt = endAtMillis ?: return _uiState.value.remainingMillis
        return (endAt - System.currentTimeMillis()).coerceAtLeast(0L)
    }

    private fun persist() {
        val state = _uiState.value
        savedState.set(KEY_TOTAL, state.totalMillis)
        savedState.set(KEY_REMAINING, state.remainingMillis)
        savedState.set<Long>(KEY_END_AT, endAtMillis)
    }

    companion object {
        val Factory: ViewModelProvider.Factory = viewModelFactory {
            initializer {
                CountdownViewModel(createSavedStateHandle())
            }
        }
    }
}

// File: app/src/main/java/com/example/countdown/MainActivity.kt
package com.example.countdown

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                CountdownScreen()
            }
        }
    }
}

@Composable
fun CountdownScreen(
    viewModel: CountdownViewModel = viewModel(factory = CountdownViewModel.Factory)
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Surface(modifier = Modifier.fillMaxSize()) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center
        ) {
            Text(
                text = formatMillis(state.remainingMillis),
                fontSize = 72.sp
            )
            Text(
                text = when {
                    state.isFinished -> "Finished"
                    state.isRunning -> "Running"
                    else -> "Ready"
                },
                fontSize = 16.sp
            )
            Spacer(modifier = Modifier.height(24.dp))

            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf(30_000L to "30s", 60_000L to "1m", 300_000L to "5m").forEach { (millis, label) ->
                    OutlinedButton(
                        onClick = { viewModel.setDuration(millis) },
                        enabled = !state.isRunning
                    ) {
                        Text(label)
                    }
                }
            }
            Spacer(modifier = Modifier.height(16.dp))

            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Button(
                    onClick = { if (state.isRunning) viewModel.pause() else viewModel.start() },
                    enabled = state.isRunning || state.remainingMillis > 0L
                ) {
                    Text(if (state.isRunning) "Pause" else "Start")
                }
                OutlinedButton(onClick = { viewModel.reset() }) {
                    Text("Reset")
                }
            }
        }
    }
}

fun formatMillis(millis: Long): String {
    val totalSeconds = (millis + 999L) / 1000L
    val hours = totalSeconds / 3600
    val minutes = (totalSeconds % 3600) / 60
    val seconds = totalSeconds % 60
    return if (hours > 0) {
        "%d:%02d:%02d".format(hours, minutes, seconds)
    } else {
        "%02d:%02d".format(minutes, seconds)
    }
}


---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt ModifierMissing] src/main/java/com/example/countdown/MainActivity.kt:40 This @Composable function emits content but doesn't have a modifier parameter. See https://mrmans0n.github.io/compose-rules/rules/#when-should-i-expose-modifier-parameters for more information.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:68 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:68 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:68 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:95 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:95 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:96 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:97 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:97 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/MainActivity.kt:98 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
