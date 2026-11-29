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
rootProject.name = "CountdownTimer"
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
    val composeBom = platform("androidx.compose:compose-bom:2024.09.00")
    implementation(composeBom)
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.2")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.5")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.5")
    implementation("androidx.lifecycle:lifecycle-viewmodel-savedstate:2.8.5")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui-tooling-preview")
    debugImplementation("androidx.compose.ui:ui-tooling")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.8.1")
}
```

```xml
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
```

```kotlin
// File: app/src/main/java/com/example/countdown/TimerState.kt
package com.example.countdown

enum class TimerStatus { IDLE, RUNNING, PAUSED, FINISHED }

data class TimerUiState(
    val durationMillis: Long = 60_000L,
    val remainingMillis: Long = 60_000L,
    val status: TimerStatus = TimerStatus.IDLE
) {
    val progress: Float
        get() = if (durationMillis <= 0L) 0f
        else (remainingMillis.toFloat() / durationMillis).coerceIn(0f, 1f)

    val formatted: String
        get() {
            val totalSeconds = (remainingMillis + 999L) / 1000L
            val minutes = totalSeconds / 60
            val seconds = totalSeconds % 60
            return "%02d:%02d".format(minutes, seconds)
        }
}
```

```kotlin
// File: app/src/main/java/com/example/countdown/TimeSource.kt
package com.example.countdown

import android.os.SystemClock

fun interface TimeSource {
    fun elapsedRealtime(): Long
}

object SystemTimeSource : TimeSource {
    override fun elapsedRealtime(): Long = SystemClock.elapsedRealtime()
}
```

```kotlin
// File: app/src/main/java/com/example/countdown/TimerViewModel.kt
package com.example.countdown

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

class TimerViewModel(
    private val savedStateHandle: SavedStateHandle,
    private val timeSource: TimeSource = SystemTimeSource
) : ViewModel() {

    private val _state = MutableStateFlow(restoreState())
    val state: StateFlow<TimerUiState> = _state.asStateFlow()

    private var tickerJob: Job? = null

    init {
        if (_state.value.status == TimerStatus.RUNNING) startTicker()
    }

    fun setDuration(seconds: Int) {
        if (_state.value.status == TimerStatus.RUNNING) return
        val millis = seconds.coerceIn(1, 99 * 60 + 59) * 1000L
        _state.value = TimerUiState(durationMillis = millis, remainingMillis = millis)
        persist(endTime = 0L)
    }

    fun start() {
        val current = _state.value
        if (current.status == TimerStatus.RUNNING) return
        val remaining =
            if (current.status == TimerStatus.FINISHED || current.remainingMillis <= 0L) current.durationMillis
            else current.remainingMillis
        _state.value = current.copy(remainingMillis = remaining, status = TimerStatus.RUNNING)
        persist(endTime = timeSource.elapsedRealtime() + remaining)
        startTicker()
    }

    fun pause() {
        if (_state.value.status != TimerStatus.RUNNING) return
        tickerJob?.cancel()
        val remaining = computeRemaining()
        _state.update { it.copy(remainingMillis = remaining, status = TimerStatus.PAUSED) }
        persist(endTime = 0L)
    }

    fun reset() {
        tickerJob?.cancel()
        _state.update { it.copy(remainingMillis = it.durationMillis, status = TimerStatus.IDLE) }
        persist(endTime = 0L)
    }

    private fun startTicker() {
        tickerJob?.cancel()
        tickerJob = viewModelScope.launch {
            while (isActive) {
                val remaining = computeRemaining()
                if (remaining <= 0L) {
                    _state.update { it.copy(remainingMillis = 0L, status = TimerStatus.FINISHED) }
                    persist(endTime = 0L)
                    break
                }
                _state.update { it.copy(remainingMillis = remaining) }
                delay((remaining % TICK_MILLIS).takeIf { it > 0L } ?: TICK_MILLIS)
            }
        }
    }

    private fun computeRemaining(): Long {
        val end = savedStateHandle.get<Long>(KEY_END_TIME) ?: 0L
        return (end - timeSource.elapsedRealtime()).coerceAtLeast(0L)
    }

    private fun persist(endTime: Long) {
        val s = _state.value
        savedStateHandle[KEY_DURATION] = s.durationMillis
        savedStateHandle[KEY_REMAINING] = s.remainingMillis
        savedStateHandle[KEY_STATUS] = s.status.name
        savedStateHandle[KEY_END_TIME] = endTime
    }

    private fun restoreState(): TimerUiState {
        val duration = savedStateHandle.get<Long>(KEY_DURATION) ?: return TimerUiState()
        val status = savedStateHandle.get<String>(KEY_STATUS)
            ?.let { runCatching { TimerStatus.valueOf(it) }.getOrNull() } ?: TimerStatus.IDLE
        val remaining = if (status == TimerStatus.RUNNING) {
            computeRemaining()
        } else {
            savedStateHandle.get<Long>(KEY_REMAINING) ?: duration
        }
        return TimerUiState(durationMillis = duration, remainingMillis = remaining, status = status)
    }

    override fun onCleared() {
        tickerJob?.cancel()
        super.onCleared()
    }

    private companion object {
        const val TICK_MILLIS = 200L
        const val KEY_DURATION = "timer_duration"
        const val KEY_REMAINING = "timer_remaining"
        const val KEY_STATUS = "timer_status"
        const val KEY_END_TIME = "timer_end_time"
    }
}
```

```kotlin
// File: app/src/main/java/com/example/countdown/TimerScreen.kt
package com.example.countdown

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel

@Composable
fun TimerScreen(viewModel: TimerViewModel = viewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    var input by rememberSaveable { mutableStateOf((state.durationMillis / 1000).toString()) }
    val editable = state.status != TimerStatus.RUNNING

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Box(contentAlignment = Alignment.Center) {
            CircularProgressIndicator(
                progress = { state.progress },
                modifier = Modifier.size(220.dp),
                strokeWidth = 10.dp
            )
            Text(
                text = state.formatted,
                fontSize = 48.sp,
                style = MaterialTheme.typography.displayMedium
            )
        }

        Spacer(Modifier.height(16.dp))

        if (state.status == TimerStatus.FINISHED) {
            Text("Time's up!", style = MaterialTheme.typography.titleLarge)
            Spacer(Modifier.height(16.dp))
        }

        OutlinedTextField(
            value = input,
            onValueChange = { value ->
                val digits = value.filter(Char::isDigit).take(4)
                input = digits
                digits.toIntOrNull()?.takeIf { it > 0 }?.let(viewModel::setDuration)
            },
            enabled = editable,
            label = { Text("Seconds") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number)
        )

        Spacer(Modifier.height(24.dp))

        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (state.status == TimerStatus.RUNNING) {
                Button(onClick = viewModel::pause) { Text("Pause") }
            } else {
                Button(onClick = viewModel::start) {
                    Text(if (state.status == TimerStatus.PAUSED) "Resume" else "Start")
                }
            }
            OutlinedButton(onClick = viewModel::reset) { Text("Reset") }
        }
    }
}
```

```kotlin
// File: app/src/main/java/com/example/countdown/MainActivity.kt
package com.example.countdown

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.ui.Modifier
import androidx.compose.foundation.layout.Box

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme {
                Scaffold(modifier = Modifier.fillMaxSize()) { padding ->
                    Box(Modifier.padding(padding)) {
                        TimerScreen()
                    }
                }
            }
        }
    }
}
```

```kotlin
// File: app/src/test/java/com/example/countdown/TimerViewModelTest.kt
package com.example.countdown

import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class TimerViewModelTest {

    private val dispatcher = StandardTestDispatcher()
    private val scope = TestScope(dispatcher)
    private val timeSource = TimeSource { scope.testScheduler.currentTime }

    @Before
    fun setUp() = Dispatchers.setMain(dispatcher)

    @After
    fun tearDown() = Dispatchers.resetMain()

    @Test
    fun countsDownToFinished() = scope.runTest {
        val vm = TimerViewModel(SavedStateHandle(), timeSource)
        vm.setDuration(3)
        vm.start()
        advanceTimeBy(3_100)
        runCurrent()
        assertEquals(TimerStatus.FINISHED, vm.state.value.status)
        assertEquals(0L, vm.state.value.remainingMillis)
    }

    @Test
    fun restoresRunningTimerFromSavedState() = scope.runTest {
        val handle = SavedStateHandle()
        val first = TimerViewModel(handle, timeSource)
        first.setDuration(10)
        first.start()
        advanceTimeBy(4_000)
        runCurrent()

        val restored = TimerViewModel(handle, timeSource)
        assertEquals(TimerStatus.RUNNING, restored.state.value.status)
        assertEquals(6_000L, restored.state.value.remainingMillis)
    }

    @Test
    fun pauseFreezesRemaining() = scope.runTest {
        val vm = TimerViewModel(SavedStateHandle(), timeSource)
        vm.setDuration(10)
        vm.start()
        advanceTimeBy(2_000)
        runCurrent()
        vm.pause()
        advanceTimeBy(5_000)
        runCurrent()
        assertEquals(TimerStatus.PAUSED, vm.state.value.status)
        assertEquals(8_000L, vm.state.value.remainingMillis)
    }
}
```


---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt ModifierMissing] src/main/java/com/example/countdown/TimerScreen.kt:35 This @Composable function emits content but doesn't have a modifier parameter. See https://mrmans0n.github.io/compose-rules/rules/#when-should-i-expose-modifier-parameters for more information.
- [detekt MagicNumber] src/main/java/com/example/countdown/TimerScreen.kt:37 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/TimerScreen.kt:71 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/TimerState.kt:16 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/TimerState.kt:16 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/TimerState.kt:17 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/TimerState.kt:18 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/TimerViewModel.kt:31 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/TimerViewModel.kt:31 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/TimerViewModel.kt:31 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] src/main/java/com/example/countdown/TimerViewModel.kt:31 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
