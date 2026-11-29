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

```kotlin
// File: gradle/libs.versions.toml (excerpt)
// [versions]
// retrofit = "2.11.0"
// okhttp = "4.12.0"
// datastore = "1.1.1"
// tink = "1.13.0"
// coroutines = "1.8.1"
// lifecycle = "2.8.4"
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
        buildConfigField("String", "BASE_URL", "\"https://api.example.com/\"")
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.1")
    implementation(platform("androidx.compose:compose-bom:2024.06.00"))
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.4")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.4")

    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")

    implementation("androidx.datastore:datastore:1.1.1")
    implementation("com.google.crypto.tink:tink-android:1.13.0")

    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-moshi:2.11.0")
    implementation("com.squareup.moshi:moshi-kotlin:1.15.1")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")
}
```

```xml
<!-- File: app/src/main/AndroidManifest.xml -->
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />

    <application
        android:name=".App"
        android:allowBackup="false"
        android:dataExtractionRules="@xml/data_extraction_rules"
        android:fullBackupContent="false"
        android:label="App"
        android:networkSecurityConfig="@xml/network_security_config"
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
<!-- File: app/src/main/res/xml/network_security_config.xml -->
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false" />
</network-security-config>
```

```xml
<!-- File: app/src/main/res/xml/data_extraction_rules.xml -->
<?xml version="1.0" encoding="utf-8"?>
<data-extraction-rules>
    <cloud-backup>
        <exclude domain="file" path="datastore/auth_tokens.pb" />
    </cloud-backup>
    <device-transfer>
        <exclude domain="file" path="datastore/auth_tokens.pb" />
    </device-transfer>
</data-extraction-rules>
```

```text
# File: app/proguard-rules.pro
-keep class com.example.app.data.remote.dto.** { *; }
-keepattributes Signature, *Annotation*
-dontwarn okhttp3.internal.platform.**
-dontwarn org.conscrypt.**
```

```kotlin
// File: app/src/main/java/com/example/app/data/auth/AuthTokens.kt
package com.example.app.data.auth

data class AuthTokens(
    val accessToken: String,
    val refreshToken: String?,
    val expiresAtEpochMs: Long?
) {
    fun isExpired(nowMs: Long = System.currentTimeMillis(), skewMs: Long = 30_000L): Boolean =
        expiresAtEpochMs != null && nowMs + skewMs >= expiresAtEpochMs
}
```

```kotlin
// File: app/src/main/java/com/example/app/data/auth/EncryptedTokenSerializer.kt
package com.example.app.data.auth

import androidx.datastore.core.CorruptionException
import androidx.datastore.core.Serializer
import com.google.crypto.tink.Aead
import org.json.JSONObject
import java.io.InputStream
import java.io.OutputStream
import java.security.GeneralSecurityException

internal class EncryptedTokenSerializer(
    private val aead: Aead
) : Serializer<AuthTokens?> {

    override val defaultValue: AuthTokens? = null

    override suspend fun readFrom(input: InputStream): AuthTokens? {
        val bytes = input.readBytes()
        if (bytes.isEmpty()) return null
        return try {
            val plain = aead.decrypt(bytes, ASSOCIATED_DATA)
            val json = JSONObject(String(plain, Charsets.UTF_8))
            if (!json.has(KEY_ACCESS)) return null
            AuthTokens(
                accessToken = json.getString(KEY_ACCESS),
                refreshToken = json.optString(KEY_REFRESH).takeIf { it.isNotEmpty() },
                expiresAtEpochMs = if (json.has(KEY_EXPIRES)) json.getLong(KEY_EXPIRES) else null
            )
        } catch (e: GeneralSecurityException) {
            throw CorruptionException("Unable to decrypt auth tokens", e)
        } catch (e: org.json.JSONException) {
            throw CorruptionException("Malformed auth tokens", e)
        }
    }

    override suspend fun writeTo(t: AuthTokens?, output: OutputStream) {
        if (t == null) {
            output.write(ByteArray(0))
            return
        }
        val json = JSONObject().apply {
            put(KEY_ACCESS, t.accessToken)
            t.refreshToken?.let { put(KEY_REFRESH, it) }
            t.expiresAtEpochMs?.let { put(KEY_EXPIRES, it) }
        }
        output.write(aead.encrypt(json.toString().toByteArray(Charsets.UTF_8), ASSOCIATED_DATA))
    }

    private companion object {
        val ASSOCIATED_DATA = "auth_tokens_v1".toByteArray(Charsets.UTF_8)
        const val KEY_ACCESS = "a"
        const val KEY_REFRESH = "r"
        const val KEY_EXPIRES = "e"
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/data/auth/TokenStore.kt
package com.example.app.data.auth

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.core.DataStoreFactory
import androidx.datastore.core.handlers.ReplaceFileCorruptionHandler
import androidx.datastore.dataStoreFile
import com.google.crypto.tink.Aead
import com.google.crypto.tink.KeyTemplates
import com.google.crypto.tink.aead.AeadConfig
import com.google.crypto.tink.integration.android.AndroidKeysetManager
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

interface TokenStore {
    val tokens: StateFlow<AuthTokens?>
    val isLoggedIn: Flow<Boolean>
    suspend fun current(): AuthTokens?
    fun currentAccessTokenBlocking(): String?
    suspend fun save(tokens: AuthTokens)
    suspend fun clear()
}

class EncryptedTokenStore(context: Context) : TokenStore {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    private val aead: Aead = run {
        AeadConfig.register()
        AndroidKeysetManager.Builder()
            .withSharedPref(context, KEYSET_NAME, KEYSET_PREFS)
            .withKeyTemplate(KeyTemplates.get("AES256_GCM"))
            .withMasterKeyUri(MASTER_KEY_URI)
            .build()
            .keysetHandle
            .getPrimitive(Aead::class.java)
    }

    private val dataStore: DataStore<AuthTokens?> = DataStoreFactory.create(
        serializer = EncryptedTokenSerializer(aead),
        corruptionHandler = ReplaceFileCorruptionHandler { null },
        scope = scope,
        produceFile = { context.applicationContext.dataStoreFile(FILE_NAME) }
    )

    override val tokens: StateFlow<AuthTokens?> = dataStore.data
        .catch { emit(null) }
        .stateIn(scope, SharingStarted.Eagerly, null)

    override val isLoggedIn: Flow<Boolean> = tokens.map { it != null }

    override suspend fun current(): AuthTokens? =
        runCatching { dataStore.data.first() }.getOrNull()

    override fun currentAccessTokenBlocking(): String? =
        tokens.value?.accessToken ?: kotlinx.coroutines.runBlocking { current()?.accessToken }

    override suspend fun save(tokens: AuthTokens) {
        dataStore.updateData { tokens }
    }

    override suspend fun clear() {
        dataStore.updateData { null }
    }

    private companion object {
        const val FILE_NAME = "auth_tokens.pb"
        const val KEYSET_NAME = "auth_token_keyset"
        const val KEYSET_PREFS = "auth_token_keyset_prefs"
        const val MASTER_KEY_URI = "android-keystore://auth_token_master_key"
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/data/remote/dto/AuthDtos.kt
package com.example.app.data.remote.dto

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass

@JsonClass(generateAdapter = false)
data class LoginRequest(
    @Json(name = "username") val username: String,
    @Json(name = "password") val password: String
)

@JsonClass(generateAdapter = false)
data class RefreshRequest(
    @Json(name = "refresh_token") val refreshToken: String
)

@JsonClass(generateAdapter = false)
data class TokenResponse(
    @Json(name = "access_token") val accessToken: String,
    @Json(name = "refresh_token") val refreshToken: String?,
    @Json(name = "expires_in") val expiresInSeconds: Long?
)

@JsonClass(generateAdapter = false)
data class UserProfileDto(
    @Json(name = "id") val id: String,
    @Json(name = "name") val name: String,
    @Json(name = "email") val email: String
)
```

```kotlin
// File: app/src/main/java/com/example/app/data/remote/AuthApi.kt
package com.example.app.data.remote

import com.example.app.data.remote.dto.LoginRequest
import com.example.app.data.remote.dto.RefreshRequest
import com.example.app.data.remote.dto.TokenResponse
import retrofit2.Call
import retrofit2.http.Body
import retrofit2.http.POST

interface AuthApi {
    @POST("auth/login")
    suspend fun login(@Body body: LoginRequest): TokenResponse

    @POST("auth/refresh")
    fun refresh(@Body body: RefreshRequest): Call<TokenResponse>
}
```

```kotlin
// File: app/src/main/java/com/example/app/data/remote/UserApi.kt
package com.example.app.data.remote

import com.example.app.data.remote.dto.UserProfileDto
import retrofit2.http.GET

interface UserApi {
    @GET("me")
    suspend fun me(): UserProfileDto
}
```

```kotlin
// File: app/src/main/java/com/example/app/data/remote/NoAuth.kt
package com.example.app.data.remote

/** Annotate Retrofit methods whose requests must not carry the bearer token. */
@Target(AnnotationTarget.FUNCTION)
@Retention(AnnotationRetention.RUNTIME)
annotation class NoAuth
```

```kotlin
// File: app/src/main/java/com/example/app/data/remote/AuthInterceptor.kt
package com.example.app.data.remote

import com.example.app.data.auth.TokenStore
import okhttp3.HttpUrl
import okhttp3.Interceptor
import okhttp3.Response
import retrofit2.Invocation

class AuthInterceptor(
    private val tokenStore: TokenStore,
    private val trustedHost: HttpUrl
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()

        val noAuth = request.tag(Invocation::class.java)
            ?.method()?.isAnnotationPresent(NoAuth::class.java) == true
        val sameHost = request.url.host == trustedHost.host && request.url.isHttps

        if (noAuth || !sameHost || request.header(HEADER) != null) {
            return chain.proceed(request)
        }

        val token = tokenStore.currentAccessTokenBlocking()
            ?: return chain.proceed(request)

        return chain.proceed(
            request.newBuilder()
                .header(HEADER, "Bearer $token")
                .build()
        )
    }

    companion object {
        const val HEADER = "Authorization"
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/data/remote/TokenAuthenticator.kt
package com.example.app.data.remote

import com.example.app.data.auth.AuthTokens
import com.example.app.data.auth.TokenStore
import com.example.app.data.remote.dto.RefreshRequest
import kotlinx.coroutines.runBlocking
import okhttp3.Authenticator
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route

class TokenAuthenticator(
    private val tokenStore: TokenStore,
    private val authApiProvider: () -> AuthApi,
    private val onSessionExpired: () -> Unit
) : Authenticator {

    private val lock = Any()

    override fun authenticate(route: Route?, response: Response): Request? {
        if (responseCount(response) >= 2) return giveUp()

        val failedToken = response.request.header(AuthInterceptor.HEADER)
            ?.removePrefix("Bearer ")
            ?: return null

        synchronized(lock) {
            val current = runBlocking { tokenStore.current() } ?: return giveUp()

            if (current.accessToken != failedToken) {
                return response.request.withToken(current.accessToken)
            }

            val refreshToken = current.refreshToken ?: return giveUp()

            val refreshed = runCatching {
                authApiProvider().refresh(RefreshRequest(refreshToken)).execute()
            }.getOrNull()

            val body = refreshed?.body()
            if (refreshed == null || !refreshed.isSuccessful || body == null) {
                return if (refreshed != null && refreshed.code() in 400..499) giveUp() else null
            }

            val newTokens = AuthTokens(
                accessToken = body.accessToken,
                refreshToken = body.refreshToken ?: refreshToken,
                expiresAtEpochMs = body.expiresInSeconds?.let { System.currentTimeMillis() + it * 1000 }
            )
            runBlocking { tokenStore.save(newTokens) }
            return response.request.withToken(newTokens.accessToken)
        }
    }

    private fun giveUp(): Request? {
        runBlocking { tokenStore.clear() }
        onSessionExpired()
        return null
    }

    private fun Request.withToken(token: String): Request =
        newBuilder().header(AuthInterceptor.HEADER, "Bearer $token").build()

    private fun responseCount(response: Response): Int {
        var r: Response? = response
        var count = 1
        while (r?.priorResponse != null) {
            count++
            r = r.priorResponse
        }
        return count
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/data/remote/NetworkModule.kt
package com.example.app.data.remote

import com.example.app.BuildConfig
import com.example.app.data.auth.TokenStore
import com.squareup.moshi.Moshi
import com.squareup.moshi.kotlin.reflect.KotlinJsonAdapterFactory
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.moshi.MoshiConverterFactory
import java.util.concurrent.TimeUnit

class NetworkModule(
    tokenStore: TokenStore,
    onSessionExpired: () -> Unit
) {
    private val baseUrl = BuildConfig.BASE_URL.toHttpUrl()

    private val moshi: Moshi = Moshi.Builder()
        .add(KotlinJsonAdapterFactory())
        .build()

    private val baseClient: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .apply {
            if (BuildConfig.DEBUG) {
                addInterceptor(
                    HttpLoggingInterceptor().apply {
                        level = HttpLoggingInterceptor.Level.BASIC
                        redactHeader(AuthInterceptor.HEADER)
                    }
                )
            }
        }
        .build()

    /** Unauthenticated client used for login and refresh to avoid recursion. */
    val authApi: AuthApi = Retrofit.Builder()
        .baseUrl(baseUrl)
        .client(baseClient)
        .addConverterFactory(MoshiConverterFactory.create(moshi))
        .build()
        .create(AuthApi::class.java)

    private val authedClient: OkHttpClient = baseClient.newBuilder()
        .addInterceptor(AuthInterceptor(tokenStore, baseUrl))
        .authenticator(TokenAuthenticator(tokenStore, { authApi }, onSessionExpired))
        .build()

    private val retrofit: Retrofit = Retrofit.Builder()
        .baseUrl(baseUrl)
        .client(authedClient)
        .addConverterFactory(MoshiConverterFactory.create(moshi))
        .build()

    fun <T> create(service: Class<T>): T = retrofit.create(service)
}
```

```kotlin
// File: app/src/main/java/com/example/app/data/AuthRepository.kt
package com.example.app.data

import com.example.app.data.auth.AuthTokens
import com.example.app.data.auth.TokenStore
import com.example.app.data.remote.AuthApi
import com.example.app.data.remote.UserApi
import com.example.app.data.remote.dto.LoginRequest
import com.example.app.data.remote.dto.UserProfileDto
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.withContext

class AuthRepository(
    private val authApi: AuthApi,
    private val userApi: UserApi,
    private val tokenStore: TokenStore,
    private val io: CoroutineDispatcher = Dispatchers.IO
) {
    val isLoggedIn: Flow<Boolean> = tokenStore.isLoggedIn

    suspend fun login(username: String, password: String): Result<Unit> = withContext(io) {
        runCatching {
            val res = authApi.login(LoginRequest(username, password))
            tokenStore.save(
                AuthTokens(
                    accessToken = res.accessToken,
                    refreshToken = res.refreshToken,
                    expiresAtEpochMs = res.expiresInSeconds?.let { System.currentTimeMillis() + it * 1000 }
                )
            )
        }
    }

    suspend fun profile(): Result<UserProfileDto> = withContext(io) {
        runCatching { userApi.me() }
    }

    suspend fun logout() = withContext(io) { tokenStore.clear() }
}
```

```kotlin
// File: app/src/main/java/com/example/app/AppContainer.kt
package com.example.app

import android.content.Context
import com.example.app.data.AuthRepository
import com.example.app.data.auth.EncryptedTokenStore
import com.example.app.data.auth.TokenStore
import com.example.app.data.remote.NetworkModule
import com.example.app.data.remote.UserApi
import kotlinx.coroutines.channels.BufferOverflow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow

class AppContainer(context: Context) {

    private val _sessionExpired = MutableSharedFlow<Unit>(
        extraBufferCapacity = 1,
        onBufferOverflow = BufferOverflow.DROP_OLDEST
    )
    val sessionExpired: SharedFlow<Unit> = _sessionExpired

    val tokenStore: TokenStore = EncryptedTokenStore(context.applicationContext)

    private val network = NetworkModule(tokenStore) { _sessionExpired.tryEmit(Unit) }

    val authRepository = AuthRepository(
        authApi = network.authApi,
        userApi = network.create(UserApi::class.java),
        tokenStore = tokenStore
    )
}
```

```kotlin
// File: app/src/main/java/com/example/app/App.kt
package com.example.app

import android.app.Application

class App : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/MainViewModel.kt
package com.example.app

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.example.app.data.AuthRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class MainUiState(
    val isLoggedIn: Boolean = false,
    val loading: Boolean = false,
    val profileName: String? = null,
    val error: String? = null
)

class MainViewModel(
    private val repository: AuthRepository,
    sessionExpired: SharedFlow<Unit>
) : ViewModel() {

    private val _state = MutableStateFlow(MainUiState())
    val state: StateFlow<MainUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            repository.isLoggedIn.collect { loggedIn ->
                _state.update { it.copy(isLoggedIn = loggedIn, profileName = if (loggedIn) it.profileName else null) }
            }
        }
        viewModelScope.launch {
            sessionExpired.collect {
                _state.update { it.copy(error = "Session expired. Please sign in again.") }
            }
        }
    }

    fun login(username: String, password: String) {
        if (username.isBlank() || password.isBlank()) {
            _state.update { it.copy(error = "Username and password are required") }
            return
        }
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            repository.login(username.trim(), password)
                .onSuccess { loadProfile() }
                .onFailure { e -> _state.update { it.copy(loading = false, error = e.message ?: "Login failed") } }
        }
    }

    fun loadProfile() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            repository.profile()
                .onSuccess { p -> _state.update { it.copy(loading = false, profileName = p.name) } }
                .onFailure { e -> _state.update { it.copy(loading = false, error = e.message ?: "Request failed") } }
        }
    }

    fun logout() {
        viewModelScope.launch { repository.logout() }
    }

    fun dismissError() = _state.update { it.copy(error = null) }

    companion object {
        val Factory: ViewModelProvider.Factory = viewModelFactory {
            initializer {
                val app = this[ViewModelProvider.AndroidViewModelFactory.APPLICATION_KEY] as App
                MainViewModel(app.container.authRepository, app.container.sessionExpired)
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
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    MainScreen()
                }
            }
        }
    }
}

@Composable
private fun MainScreen(vm: MainViewModel = viewModel(factory = MainViewModel.Factory)) {
    val state by vm.state.collectAsStateWithLifecycle()
    var username by rememberSaveable { mutableStateOf("") }
    var password by mutableStateOf("")

    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (state.isLoggedIn) {
            Text(state.profileName?.let { "Signed in as $it" } ?: "Signed in")
            Button(onClick = vm::loadProfile, enabled = !state.loading) { Text("Load profile") }
            Button(onClick = vm::logout) { Text("Log out") }
        } else {
            OutlinedTextField(
                value = username,
                onValueChange = { username = it },
                label = { Text("Username") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )
            OutlinedTextField(
                value = password,
                onValueChange = { password = it },
                label = { Text("Password") },
                singleLine = true,
                visualTransformation = PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                modifier = Modifier.fillMaxWidth()
            )
            Button(
                onClick = { vm.login(username, password) },
                enabled = !state.loading,
                modifier = Modifier.fillMaxWidth()
            ) { Text("Sign in") }
        }

        if (state.loading) CircularProgressIndicator()

        state.error?.let { msg ->
            Text(msg, color = MaterialTheme.colorScheme.error)
            TextButton(onClick = vm::dismissError) { Text("Dismiss") }
        }
    }
}
```


---
Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt RememberMissing] MainActivity.kt:48 Using `mutableStateOf` in a @Composable function without it being inside of a remember function. If you don't remember the state instance, a new state instance will be created when the function is rec
- [detekt ReturnCount] data/auth/EncryptedTokenSerializer.kt:17 Function readFrom has 3 return statements which exceeds the limit of 2.
- [detekt MagicNumber] data/AuthRepository.kt:29 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt ReturnCount] data/remote/AuthInterceptor.kt:14 Function intercept has 3 return statements which exceeds the limit of 2.
- [detekt MagicNumber] data/remote/NetworkModule.kt:25 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] data/remote/NetworkModule.kt:26 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] data/remote/NetworkModule.kt:27 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt ReturnCount] data/remote/TokenAuthenticator.kt:20 Function authenticate has 7 return statements which exceeds the limit of 2.
- [detekt MagicNumber] data/remote/TokenAuthenticator.kt:42 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] data/remote/TokenAuthenticator.kt:42 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] data/remote/TokenAuthenticator.kt:48 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
