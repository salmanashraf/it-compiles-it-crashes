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
// File: app/build.gradle.kts
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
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
        buildConfigField("String", "API_BASE_URL", "\"https://api.example.com/v1/\"")
    }

    buildFeatures {
        buildConfig = true
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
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
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.4")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.8.4")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-gson:2.11.0")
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
        android:label="@string/app_name"
        android:supportsRtl="true" />

</manifest>
```

```text
# File: app/proguard-rules.pro
-keep class com.example.app.data.remote.** { *; }
-keepattributes Signature
-keepattributes *Annotation*
```

```kotlin
// File: app/src/main/java/com/example/app/App.kt
package com.example.app

import android.app.Application
import com.example.app.di.AppContainer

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
// File: app/src/main/java/com/example/app/auth/TokenCipher.kt
package com.example.app.auth

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.GeneralSecurityException
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Encrypts and decrypts strings with an AES-256/GCM key that is generated and
 * held inside the Android Keystore and never leaves secure hardware where available.
 */
internal class TokenCipher {

    private val keyStore: KeyStore = KeyStore.getInstance(ANDROID_KEYSTORE).apply { load(null) }

    @Synchronized
    @Throws(GeneralSecurityException::class)
    fun encrypt(plaintext: String): String {
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
        val ciphertext = cipher.doFinal(plaintext.toByteArray(Charsets.UTF_8))
        return encode(cipher.iv) + SEPARATOR + encode(ciphertext)
    }

    @Synchronized
    @Throws(GeneralSecurityException::class)
    fun decrypt(payload: String): String {
        val parts = payload.split(SEPARATOR)
        if (parts.size != 2) throw GeneralSecurityException("Malformed encrypted payload")
        val iv = decode(parts[0])
        val ciphertext = decode(parts[1])
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), GCMParameterSpec(GCM_TAG_BITS, iv))
        return String(cipher.doFinal(ciphertext), Charsets.UTF_8)
    }

    @Synchronized
    private fun getOrCreateKey(): SecretKey {
        (keyStore.getKey(KEY_ALIAS, null) as? SecretKey)?.let { return it }

        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEYSTORE)
        generator.init(
            KeyGenParameterSpec.Builder(
                KEY_ALIAS,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(KEY_SIZE_BITS)
                .setRandomizedEncryptionRequired(true)
                .build(),
        )
        return generator.generateKey()
    }

    private fun encode(bytes: ByteArray): String = Base64.encodeToString(bytes, Base64.NO_WRAP)

    private fun decode(value: String): ByteArray = Base64.decode(value, Base64.NO_WRAP)

    private companion object {
        const val ANDROID_KEYSTORE = "AndroidKeyStore"
        const val KEY_ALIAS = "com.example.app.auth.token_key"
        const val TRANSFORMATION = "AES/GCM/NoPadding"
        const val KEY_SIZE_BITS = 256
        const val GCM_TAG_BITS = 128
        const val SEPARATOR = ":"
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/auth/TokenStorage.kt
package com.example.app.auth

import android.content.Context
import android.content.SharedPreferences
import android.util.Log
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Persists the auth token encrypted with a Keystore-backed key.
 * Plaintext is only ever held in memory; the on-disk value is ciphertext.
 */
class TokenStorage(context: Context) {

    private val prefs: SharedPreferences =
        context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    private val cipher = TokenCipher()

    private val _token = MutableStateFlow(readToken())
    val token: StateFlow<String?> = _token.asStateFlow()

    fun getToken(): String? = _token.value

    @Throws(Exception::class)
    fun saveToken(token: String) {
        val encrypted = cipher.encrypt(token)
        prefs.edit().putString(KEY_TOKEN, encrypted).apply()
        _token.value = token
    }

    fun clear() {
        prefs.edit().remove(KEY_TOKEN).apply()
        _token.value = null
    }

    private fun readToken(): String? {
        val stored = prefs.getString(KEY_TOKEN, null) ?: return null
        return try {
            cipher.decrypt(stored)
        } catch (e: Exception) {
            Log.w(TAG, "Stored auth token could not be decrypted; discarding it")
            prefs.edit().remove(KEY_TOKEN).apply()
            null
        }
    }

    private companion object {
        const val TAG = "TokenStorage"
        const val PREFS_NAME = "secure_auth_prefs"
        const val KEY_TOKEN = "auth_token"
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/auth/AuthInterceptor.kt
package com.example.app.auth

import okhttp3.Interceptor
import okhttp3.Response

/**
 * Attaches the stored bearer token to every outgoing request.
 */
class AuthInterceptor(
    private val tokenStorage: TokenStorage,
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        val token = tokenStorage.getToken() ?: return chain.proceed(original)

        val authenticated = original.newBuilder()
            .header(HEADER_AUTHORIZATION, "$BEARER_PREFIX$token")
            .build()
        return chain.proceed(authenticated)
    }

    private companion object {
        const val HEADER_AUTHORIZATION = "Authorization"
        const val BEARER_PREFIX = "Bearer "
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/auth/TokenAuthenticator.kt
package com.example.app.auth

import okhttp3.Authenticator
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route

/**
 * Invoked by OkHttp on HTTP 401. If the rejected token is still the current one,
 * it is cleared so the session falls back to the logged-out state. No retry is attempted.
 */
class TokenAuthenticator(
    private val tokenStorage: TokenStorage,
) : Authenticator {

    override fun authenticate(route: Route?, response: Response): Request? {
        val sentToken = response.request.header(HEADER_AUTHORIZATION)
            ?.removePrefix(BEARER_PREFIX)
            ?: return null

        if (sentToken == tokenStorage.getToken()) {
            tokenStorage.clear()
        }
        return null
    }

    private companion object {
        const val HEADER_AUTHORIZATION = "Authorization"
        const val BEARER_PREFIX = "Bearer "
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/data/remote/ApiService.kt
package com.example.app.data.remote

import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST

data class LoginRequest(
    val email: String,
    val password: String,
)

data class LoginResponse(
    val token: String,
)

data class UserDto(
    val id: String,
    val name: String,
    val email: String,
)

interface AuthApi {
    @POST("auth/login")
    suspend fun login(@Body body: LoginRequest): LoginResponse
}

interface UserApi {
    @GET("users/me")
    suspend fun me(): UserDto
}
```

```kotlin
// File: app/src/main/java/com/example/app/data/AuthRepository.kt
package com.example.app.data

import com.example.app.auth.TokenStorage
import com.example.app.data.remote.AuthApi
import com.example.app.data.remote.LoginRequest
import com.example.app.data.remote.UserApi
import com.example.app.data.remote.UserDto
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext

class AuthRepository(
    private val authApi: AuthApi,
    private val userApi: UserApi,
    private val tokenStorage: TokenStorage,
) {

    val isLoggedIn: Flow<Boolean> = tokenStorage.token.map { it != null }

    suspend fun login(email: String, password: String): Result<Unit> =
        withContext(Dispatchers.IO) {
            suspendRunCatching {
                val response = authApi.login(LoginRequest(email, password))
                tokenStorage.saveToken(response.token)
            }
        }

    suspend fun fetchCurrentUser(): Result<UserDto> =
        withContext(Dispatchers.IO) {
            suspendRunCatching { userApi.me() }
        }

    fun logout() {
        tokenStorage.clear()
    }
}

private inline fun <T> suspendRunCatching(block: () -> T): Result<T> =
    try {
        Result.success(block())
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        Result.failure(e)
    }
```

```kotlin
// File: app/src/main/java/com/example/app/di/AppContainer.kt
package com.example.app.di

import android.content.Context
import com.example.app.BuildConfig
import com.example.app.auth.AuthInterceptor
import com.example.app.auth.TokenAuthenticator
import com.example.app.auth.TokenStorage
import com.example.app.data.AuthRepository
import com.example.app.data.remote.AuthApi
import com.example.app.data.remote.UserApi
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

class AppContainer(context: Context) {

    val tokenStorage = TokenStorage(context)

    private val okHttpClient: OkHttpClient = OkHttpClient.Builder()
        .addInterceptor(AuthInterceptor(tokenStorage))
        .authenticator(TokenAuthenticator(tokenStorage))
        .connectTimeout(30, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .build()

    private val retrofit: Retrofit = Retrofit.Builder()
        .baseUrl(BuildConfig.API_BASE_URL)
        .client(okHttpClient)
        .addConverterFactory(GsonConverterFactory.create())
        .build()

    val authRepository = AuthRepository(
        authApi = retrofit.create(AuthApi::class.java),
        userApi = retrofit.create(UserApi::class.java),
        tokenStorage = tokenStorage,
    )
}
```

```kotlin
// File: app/src/main/java/com/example/app/ui/MainViewModel.kt
package com.example.app.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.example.app.data.AuthRepository
import com.example.app.data.remote.UserDto
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class MainUiState(
    val isLoggedIn: Boolean = false,
    val user: UserDto? = null,
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
)

class MainViewModel(
    private val repository: AuthRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(MainUiState())
    val uiState: StateFlow<MainUiState> = _uiState.asStateFlow()

    private var profileJob: Job? = null

    init {
        viewModelScope.launch {
            repository.isLoggedIn.collect { loggedIn ->
                _uiState.update { state ->
                    if (loggedIn) {
                        state.copy(isLoggedIn = true)
                    } else {
                        state.copy(isLoggedIn = false, user = null, isLoading = false)
                    }
                }
                if (loggedIn && _uiState.value.user == null) {
                    loadCurrentUser()
                }
            }
        }
    }

    fun login(email: String, password: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            repository.login(email, password)
                .onSuccess { loadCurrentUser() }
                .onFailure { error ->
                    _uiState.update {
                        it.copy(isLoading = false, errorMessage = error.message ?: "Login failed")
                    }
                }
        }
    }

    fun loadCurrentUser() {
        if (profileJob?.isActive == true) return
        profileJob = viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            repository.fetchCurrentUser()
                .onSuccess { user ->
                    _uiState.update { it.copy(isLoading = false, user = user) }
                }
                .onFailure { error ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = error.message ?: "Failed to load profile",
                        )
                    }
                }
        }
    }

    fun logout() {
        repository.logout()
    }

    companion object {
        fun factory(repository: AuthRepository): ViewModelProvider.Factory =
            viewModelFactory {
                initializer { MainViewModel(repository) }
            }
    }
}
```


---
The project did not compile. First compiler errors:
- e: org.jetbrains.kotlin.fir.pipeline.IrGenerationExtensionException: The Compose Compiler requires the Compose Runtime to be on the class path, but none could be found. The compose compiler plugin you are using expects a minimum runtime version of 1.0.0.
- e: org.jetbrains.kotlin.fir.pipeline.IrGenerationExtensionException: The Compose Compiler requires the Compose Runtime to be on the class path, but none could be found. The compose compiler plugin you are using expects a minimum runtime version of 1.0.0.

Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt TooGenericExceptionCaught] auth/TokenStorage.kt:42 The caught exception is too generic. Prefer catching specific exceptions to the case that is currently handled.
- [detekt SwallowedException] auth/TokenStorage.kt:42 The caught exception is swallowed. The original exception could be lost.
- [detekt TooGenericExceptionCaught] data/AuthRepository.kt:45 The caught exception is too generic. Prefer catching specific exceptions to the case that is currently handled.
- [detekt MagicNumber] di/AppContainer.kt:23 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] di/AppContainer.kt:24 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] di/AppContainer.kt:25 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
