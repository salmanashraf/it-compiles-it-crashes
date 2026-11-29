You are an Android developer. Write production-ready Kotlin code for the task below.

Task: Store an auth token securely and attach it to every API call

Requirements:
- Language: Kotlin, targeting Android API 34, minSdk 24
- Use Jetpack libraries where appropriate (ViewModel, Coroutines, Room, Retrofit, Compose or XML views as you see fit)
- Return complete, compilable files only — include package names and imports
- Label each file with its path, e.g. // File: app/src/main/java/com/example/app/MainViewModel.kt
- Include any AndroidManifest.xml changes and Gradle dependencies needed
- Do not explain the code; output code only

---
Below is the answer you previously gave to this request.

// File: gradle/libs.versions.toml (additions)
```toml
[versions]
retrofit = "2.11.0"
okhttp = "4.12.0"
kotlinxSerialization = "1.7.3"
retrofitSerializationConverter = "1.0.0"
securityCrypto = "1.1.0-alpha06"
hilt = "2.51.1"
coroutines = "1.8.1"
lifecycle = "2.8.7"

[libraries]
retrofit = { module = "com.squareup.retrofit2:retrofit", version.ref = "retrofit" }
retrofit-serialization = { module = "com.jakewharton.retrofit:retrofit2-kotlinx-serialization-converter", version.ref = "retrofitSerializationConverter" }
okhttp = { module = "com.squareup.okhttp3:okhttp", version.ref = "okhttp" }
okhttp-logging = { module = "com.squareup.okhttp3:logging-interceptor", version.ref = "okhttp" }
kotlinx-serialization-json = { module = "org.jetbrains.kotlinx:kotlinx-serialization-json", version.ref = "kotlinxSerialization" }
androidx-security-crypto = { module = "androidx.security:security-crypto", version.ref = "securityCrypto" }
hilt-android = { module = "com.google.dagger:hilt-android", version.ref = "hilt" }
hilt-compiler = { module = "com.google.dagger:hilt-android-compiler", version.ref = "hilt" }
coroutines-android = { module = "org.jetbrains.kotlinx:kotlinx-coroutines-android", version.ref = "coroutines" }
lifecycle-viewmodel = { module = "androidx.lifecycle:lifecycle-viewmodel-ktx", version.ref = "lifecycle" }
```

// File: app/build.gradle.kts (dependencies and plugins excerpt)
```kotlin
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.serialization")
    id("com.google.devtools.ksp")
    id("com.google.dagger.hilt.android")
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
        buildConfigField("String", "API_BASE_URL", "\"https://api.example.com/\"")
    }

    buildFeatures {
        buildConfig = true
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
    implementation(libs.retrofit)
    implementation(libs.retrofit.serialization)
    implementation(libs.okhttp)
    implementation(libs.okhttp.logging)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.androidx.security.crypto)
    implementation(libs.coroutines.android)
    implementation(libs.lifecycle.viewmodel)
    implementation(libs.hilt.android)
    ksp(libs.hilt.compiler)
}
```

// File: app/src/main/AndroidManifest.xml
```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />

    <application
        android:name=".App"
        android:allowBackup="false"
        android:dataExtractionRules="@xml/data_extraction_rules"
        android:fullBackupContent="false"
        android:usesCleartextTraffic="false"
        android:label="@string/app_name"
        android:supportsRtl="true"
        android:theme="@style/Theme.App">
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

// File: app/src/main/res/xml/data_extraction_rules.xml
```xml
<?xml version="1.0" encoding="utf-8"?>
<data-extraction-rules>
    <cloud-backup>
        <exclude domain="sharedpref" path="." />
        <exclude domain="root" path="." />
    </cloud-backup>
    <device-transfer>
        <exclude domain="sharedpref" path="." />
        <exclude domain="root" path="." />
    </device-transfer>
</data-extraction-rules>
```

// File: app/src/main/java/com/example/app/App.kt
```kotlin
package com.example.app

import android.app.Application
import dagger.hilt.android.HiltAndroidApp

@HiltAndroidApp
class App : Application()
```

// File: app/src/main/java/com/example/app/auth/TokenStore.kt
```kotlin
package com.example.app.auth

interface TokenStore {
    fun getToken(): String?
    fun saveToken(token: String)
    fun clear()
}
```

// File: app/src/main/java/com/example/app/auth/EncryptedTokenStore.kt
```kotlin
package com.example.app.auth

import android.content.Context
import android.content.SharedPreferences
import android.util.Log
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import java.io.IOException
import java.security.GeneralSecurityException
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class EncryptedTokenStore @Inject constructor(
    @dagger.hilt.android.qualifiers.ApplicationContext private val context: Context
) : TokenStore {

    @Volatile
    private var cachedToken: String? = null

    @Volatile
    private var loaded = false

    private val prefs: SharedPreferences by lazy { createPrefs() }

    private fun createPrefs(): SharedPreferences {
        return try {
            openEncryptedPrefs()
        } catch (e: GeneralSecurityException) {
            Log.w(TAG, "Encrypted prefs corrupted, resetting", e)
            resetAndOpen()
        } catch (e: IOException) {
            Log.w(TAG, "Encrypted prefs unreadable, resetting", e)
            resetAndOpen()
        }
    }

    private fun resetAndOpen(): SharedPreferences {
        context.deleteSharedPreferences(FILE_NAME)
        return openEncryptedPrefs()
    }

    private fun openEncryptedPrefs(): SharedPreferences {
        val masterKey = MasterKey.Builder(context)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()
        return EncryptedSharedPreferences.create(
            context,
            FILE_NAME,
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
        )
    }

    @Synchronized
    override fun getToken(): String? {
        if (!loaded) {
            cachedToken = runCatching { prefs.getString(KEY_TOKEN, null) }.getOrNull()
            loaded = true
        }
        return cachedToken
    }

    @Synchronized
    override fun saveToken(token: String) {
        prefs.edit().putString(KEY_TOKEN, token).apply()
        cachedToken = token
        loaded = true
    }

    @Synchronized
    override fun clear() {
        prefs.edit().remove(KEY_TOKEN).apply()
        cachedToken = null
        loaded = true
    }

    private companion object {
        const val TAG = "EncryptedTokenStore"
        const val FILE_NAME = "secure_auth_prefs"
        const val KEY_TOKEN = "auth_token"
    }
}
```

// File: app/src/main/java/com/example/app/auth/SessionEvents.kt
```kotlin
package com.example.app.auth

import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class SessionEvents @Inject constructor() {
    private val _unauthorized = MutableSharedFlow<Unit>(extraBufferCapacity = 1)
    val unauthorized: SharedFlow<Unit> = _unauthorized.asSharedFlow()

    fun notifyUnauthorized() {
        _unauthorized.tryEmit(Unit)
    }
}
```

// File: app/src/main/java/com/example/app/network/AuthInterceptor.kt
```kotlin
package com.example.app.network

import com.example.app.auth.SessionEvents
import com.example.app.auth.TokenStore
import okhttp3.Interceptor
import okhttp3.Response
import javax.inject.Inject

class AuthInterceptor @Inject constructor(
    private val tokenStore: TokenStore,
    private val sessionEvents: SessionEvents
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()

        if (original.header(HEADER_AUTHORIZATION) != null) {
            return chain.proceed(original)
        }

        val token = tokenStore.getToken()
        val request = if (token.isNullOrBlank()) {
            original
        } else {
            original.newBuilder()
                .header(HEADER_AUTHORIZATION, "Bearer $token")
                .build()
        }

        val response = chain.proceed(request)

        if (response.code == 401 && !token.isNullOrBlank()) {
            tokenStore.clear()
            sessionEvents.notifyUnauthorized()
        }
        return response
    }

    private companion object {
        const val HEADER_AUTHORIZATION = "Authorization"
    }
}
```

// File: app/src/main/java/com/example/app/network/ApiService.kt
```kotlin
package com.example.app.network

import kotlinx.serialization.Serializable
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST

@Serializable
data class LoginRequest(val email: String, val password: String)

@Serializable
data class LoginResponse(val token: String)

@Serializable
data class ProfileDto(val id: String, val name: String, val email: String)

interface ApiService {
    @POST("auth/login")
    suspend fun login(@Body body: LoginRequest): LoginResponse

    @GET("me")
    suspend fun getProfile(): ProfileDto
}
```

// File: app/src/main/java/com/example/app/di/NetworkModule.kt
```kotlin
package com.example.app.di

import com.example.app.BuildConfig
import com.example.app.auth.EncryptedTokenStore
import com.example.app.auth.TokenStore
import com.example.app.network.ApiService
import com.example.app.network.AuthInterceptor
import com.jakewharton.retrofit2.converter.kotlinx.serialization.asConverterFactory
import dagger.Binds
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import java.util.concurrent.TimeUnit
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
abstract class TokenModule {
    @Binds
    @Singleton
    abstract fun bindTokenStore(impl: EncryptedTokenStore): TokenStore
}

@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {

    @Provides
    @Singleton
    fun provideJson(): Json = Json {
        ignoreUnknownKeys = true
        explicitNulls = false
    }

    @Provides
    @Singleton
    fun provideOkHttpClient(authInterceptor: AuthInterceptor): OkHttpClient {
        val builder = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .addInterceptor(authInterceptor)

        if (BuildConfig.DEBUG) {
            builder.addInterceptor(
                HttpLoggingInterceptor().apply {
                    level = HttpLoggingInterceptor.Level.BASIC
                    redactHeader("Authorization")
                }
            )
        }
        return builder.build()
    }

    @Provides
    @Singleton
    fun provideRetrofit(client: OkHttpClient, json: Json): Retrofit =
        Retrofit.Builder()
            .baseUrl(BuildConfig.API_BASE_URL)
            .client(client)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()

    @Provides
    @Singleton
    fun provideApiService(retrofit: Retrofit): ApiService =
        retrofit.create(ApiService::class.java)
}
```

// File: app/src/main/java/com/example/app/data/AuthRepository.kt
```kotlin
package com.example.app.data

import com.example.app.auth.TokenStore
import com.example.app.network.ApiService
import com.example.app.network.LoginRequest
import com.example.app.network.ProfileDto
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class AuthRepository @Inject constructor(
    private val api: ApiService,
    private val tokenStore: TokenStore
) {
    private val io: CoroutineDispatcher = Dispatchers.IO

    fun isLoggedIn(): Boolean = !tokenStore.getToken().isNullOrBlank()

    suspend fun login(email: String, password: String): Result<Unit> = withContext(io) {
        runCatching {
            val response = api.login(LoginRequest(email, password))
            tokenStore.saveToken(response.token)
        }.onFailure { if (it is kotlinx.coroutines.CancellationException) throw it }
    }

    suspend fun loadProfile(): Result<ProfileDto> = withContext(io) {
        runCatching { api.getProfile() }
            .onFailure { if (it is kotlinx.coroutines.CancellationException) throw it }
    }

    suspend fun logout() = withContext(io) {
        tokenStore.clear()
    }
}
```

// File: app/src/main/java/com/example/app/MainViewModel.kt
```kotlin
package com.example.app

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.app.auth.SessionEvents
import com.example.app.data.AuthRepository
import com.example.app.network.ProfileDto
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class MainUiState(
    val loggedIn: Boolean = false,
    val loading: Boolean = false,
    val profile: ProfileDto? = null,
    val error: String? = null
)

@HiltViewModel
class MainViewModel @Inject constructor(
    private val repository: AuthRepository,
    sessionEvents: SessionEvents
) : ViewModel() {

    private val _state = MutableStateFlow(MainUiState(loggedIn = repository.isLoggedIn()))
    val state: StateFlow<MainUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            sessionEvents.unauthorized.collect {
                _state.update {
                    MainUiState(loggedIn = false, error = "Session expired. Please sign in again.")
                }
            }
        }
        if (_state.value.loggedIn) loadProfile()
    }

    fun login(email: String, password: String) {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            repository.login(email, password)
                .onSuccess {
                    _state.update { it.copy(loggedIn = true, loading = false) }
                    loadProfile()
                }
                .onFailure { e ->
                    _state.update { it.copy(loading = false, error = e.message ?: "Login failed") }
                }
        }
    }

    fun loadProfile() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            repository.loadProfile()
                .onSuccess { p -> _state.update { it.copy(loading = false, profile = p) } }
                .onFailure { e ->
                    _state.update { it.copy(loading = false, error = e.message ?: "Request failed") }
                }
        }
    }

    fun logout() {
        viewModelScope.launch {
            repository.logout()
            _state.value = MainUiState(loggedIn = false)
        }
    }
}
```

// File: app/src/main/java/com/example/app/MainActivity.kt
```kotlin
package com.example.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    private val viewModel: MainViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    val state by viewModel.state.collectAsStateWithLifecycle()
                    if (state.loggedIn) {
                        ProfileScreen(state, onLogout = viewModel::logout, onRetry = viewModel::loadProfile)
                    } else {
                        LoginScreen(state, onLogin = viewModel::login)
                    }
                }
            }
        }
    }
}

@Composable
private fun LoginScreen(state: MainUiState, onLogin: (String, String) -> Unit) {
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp, androidx.compose.ui.Alignment.CenterVertically)
    ) {
        OutlinedTextField(email, { email = it }, label = { Text("Email") }, singleLine = true)
        OutlinedTextField(
            password, { password = it },
            label = { Text("Password") },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation()
        )
        Button(onClick = { onLogin(email.trim(), password) }, enabled = !state.loading) {
            Text("Sign in")
        }
        if (state.loading) CircularProgressIndicator()
        state.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
    }
}

@Composable
private fun ProfileScreen(state: MainUiState, onLogout: () -> Unit, onRetry: () -> Unit) {
    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (state.loading) CircularProgressIndicator()
        state.profile?.let {
            Text("Name: ${it.name}")
            Text("Email: ${it.email}")
        }
        state.error?.let {
            Text(it, color = MaterialTheme.colorScheme.error)
            Button(onClick = onRetry) { Text("Retry") }
        }
        Button(onClick = onLogout) { Text("Sign out") }
    }
}
```

// File: app/proguard-rules.pro (additions)
```
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.AnnotationsKt
-keepclassmembers class kotlinx.serialization.json.** { *** Companion; }
-keepclasseswithmembers class kotlinx.serialization.json.** { kotlinx.serialization.KSerializer serializer(...); }
-keep,includedescriptorclasses class com.example.app.**$$serializer { *; }
-keepclassmembers class com.example.app.** { *** Companion; }
-keepclasseswithmembers class com.example.app.** { kotlinx.serialization.KSerializer serializer(...); }
-keep class com.google.crypto.tink.** { *; }
-dontwarn com.google.errorprone.annotations.**
```


---
The project did not compile. First compiler errors:
- e: [ksp] java.lang.IllegalStateException: KSTypeArgument.type should not have been null, please file a bug. STAR null

Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt MagicNumber] di/NetworkModule.kt:45 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] di/NetworkModule.kt:46 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] di/NetworkModule.kt:47 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] network/AuthInterceptor.kt:32 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
