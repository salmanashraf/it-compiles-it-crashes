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

rootProject.name = "SecureAuth"
include(":app")
```

```kotlin
// File: build.gradle.kts

plugins {
    id("com.android.application") version "8.7.3" apply false
    id("org.jetbrains.kotlin.android") version "2.0.21" apply false
}
```

```properties
# File: gradle/wrapper/gradle-wrapper.properties

distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.9-bin.zip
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
    namespace = "com.example.app"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.app"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"

        // Replace with your production HTTPS API origin.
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
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
}
```

```xml
<!-- File: app/src/main/AndroidManifest.xml -->

<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />

    <application
        android:name=".AuthApplication"
        android:allowBackup="false"
        android:label="Secure Auth"
        android:supportsRtl="true"
        android:usesCleartextTraffic="false" />
</manifest>
```

```kotlin
// File: app/src/main/java/com/example/app/auth/SecureTokenStore.kt

package com.example.app.auth

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.security.GeneralSecurityException
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

// Android Keystore AES/GCM:
// https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec
class SecureTokenStore internal constructor(context: Context) {
    private val lock = Any()
    private val file = AtomicFile(
        File(context.applicationContext.noBackupFilesDir, "auth_token.bin")
    )
    private val alias = "${context.packageName}.auth.aes.v1"
    private val associatedData =
        "${context.packageName}:auth-token:v1".toByteArray(Charsets.UTF_8)

    suspend fun save(token: String) {
        require(isValidToken(token)) { "Invalid bearer token" }

        withContext(Dispatchers.IO) {
            synchronized(lock) {
                val encoded = protect {
                    val cipher = Cipher.getInstance(TRANSFORMATION)
                    cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
                    cipher.updateAAD(associatedData)

                    val plaintext = token.toByteArray(Charsets.UTF_8)
                    val ciphertext = try {
                        cipher.doFinal(plaintext)
                    } finally {
                        plaintext.fill(0)
                    }

                    check(cipher.iv.size == IV_BYTES)
                    byteArrayOf(VERSION) + cipher.iv + ciphertext
                }

                var output: FileOutputStream? = null
                try {
                    output = file.startWrite()
                    output.write(encoded)
                    file.finishWrite(output)
                } catch (exception: IOException) {
                    file.failWrite(output)
                    throw IOException("Unable to persist authentication token", exception)
                } finally {
                    encoded.fill(0)
                }
            }
        }
    }

    suspend fun clear() {
        withContext(Dispatchers.IO) {
            synchronized(lock) {
                file.delete()
                if (file.baseFile.exists()) {
                    throw IOException("Unable to delete authentication token")
                }
            }
        }
    }

    // Called synchronously by OkHttp on its request thread.
    // Storage or cryptographic failures abort the request.
    internal fun readForRequest(): String? = synchronized(lock) {
        val input = try {
            file.openRead()
        } catch (exception: java.io.FileNotFoundException) {
            if (!file.baseFile.exists()) return@synchronized null
            throw IOException("Unable to read authentication token", exception)
        }

        val encoded = input.use { stream ->
            val bytes = stream.readBytes(MAX_RECORD_BYTES + 1)
            if (bytes.size > MAX_RECORD_BYTES) {
                throw IOException("Authentication token record exceeds size limit")
            }
            bytes
        }

        try {
            if (encoded.size < 1 + IV_BYTES + TAG_BYTES || encoded[0] != VERSION) {
                throw IOException("Invalid authentication token record")
            }

            protect {
                val cipher = Cipher.getInstance(TRANSFORMATION)
                cipher.init(
                    Cipher.DECRYPT_MODE,
                    getExistingKey(),
                    GCMParameterSpec(TAG_BITS, encoded.copyOfRange(1, 1 + IV_BYTES))
                )
                cipher.updateAAD(associatedData)

                val plaintext = cipher.doFinal(
                    encoded,
                    1 + IV_BYTES,
                    encoded.size - 1 - IV_BYTES
                )

                try {
                    val token = plaintext.toString(Charsets.UTF_8)
                    if (!isValidToken(token)) {
                        throw IOException("Invalid stored authentication token")
                    }
                    token
                } finally {
                    plaintext.fill(0)
                }
            }
        } finally {
            encoded.fill(0)
        }
    }

    private fun keyStore(): KeyStore =
        KeyStore.getInstance("AndroidKeyStore").apply { load(null) }

    private fun getExistingKey(): SecretKey =
        keyStore().getKey(alias, null) as? SecretKey
            ?: throw IOException("Authentication encryption key is unavailable")

    private fun getOrCreateKey(): SecretKey {
        val store = keyStore()
        if (store.containsAlias(alias)) {
            return store.getKey(alias, null) as? SecretKey
                ?: throw IOException("Invalid authentication encryption key")
        }

        return KeyGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_AES,
            "AndroidKeyStore"
        ).apply {
            init(
                KeyGenParameterSpec.Builder(
                    alias,
                    KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
                )
                    .setKeySize(256)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                    .setRandomizedEncryptionRequired(true)
                    .build()
            )
        }.generateKey()
    }

    private fun <T> protect(block: () -> T): T {
        try {
            return block()
        } catch (exception: GeneralSecurityException) {
            throw IOException("Authentication token encryption failed", exception)
        }
    }

    private fun isValidToken(token: String): Boolean =
        token.length in 1..MAX_TOKEN_BYTES &&
            token.all {
                it in 'A'..'Z' ||
                    it in 'a'..'z' ||
                    it in '0'..'9' ||
                    it in "-._~+/="
            }

    private companion object {
        const val TRANSFORMATION = "AES/GCM/NoPadding"
        const val VERSION: Byte = 1
        const val IV_BYTES = 12
        const val TAG_BITS = 128
        const val TAG_BYTES = TAG_BITS / 8
        const val MAX_TOKEN_BYTES = 8_192
        const val MAX_RECORD_BYTES = 1 + IV_BYTES + MAX_TOKEN_BYTES + TAG_BYTES
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/network/AuthInterceptor.kt

package com.example.app.network

import com.example.app.auth.SecureTokenStore
import java.io.IOException
import okhttp3.HttpUrl
import okhttp3.Interceptor
import okhttp3.Response

class AuthInterceptor internal constructor(
    private val tokenStore: SecureTokenStore,
    private val apiOrigin: HttpUrl
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val url = request.url

        if (!url.isHttps ||
            url.host != apiOrigin.host ||
            url.port != apiOrigin.port
        ) {
            throw IOException("Authenticated requests require the configured HTTPS origin")
        }

        val token = tokenStore.readForRequest()
            ?: throw IOException("Authentication is required")

        return chain.proceed(
            request.newBuilder()
                .header("Authorization", "Bearer $token")
                .build()
        )
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/network/ApiService.kt

package com.example.app.network

import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.http.GET
import retrofit2.http.Streaming

interface ApiService {
    @Streaming
    @GET("v1/me")
    suspend fun getCurrentUser(): Response<ResponseBody>
}
```

```kotlin
// File: app/src/main/java/com/example/app/AppContainer.kt

package com.example.app

import android.content.Context
import com.example.app.auth.SecureTokenStore
import com.example.app.network.ApiService
import com.example.app.network.AuthInterceptor
import java.util.concurrent.TimeUnit
import okhttp3.OkHttpClient
import okhttp3.HttpUrl.Companion.toHttpUrl
import retrofit2.Retrofit

class AppContainer(context: Context) {
    val tokenStore = SecureTokenStore(context.applicationContext)

    private val apiBaseUrl = BuildConfig.API_BASE_URL.toHttpUrl().also {
        require(it.isHttps) { "API_BASE_URL must use HTTPS" }
        require(it.username.isEmpty() && it.password.isEmpty())
        require(it.query == null && it.fragment == null)
        require(it.encodedPath.endsWith("/"))
    }

    private val authenticatedClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .callTimeout(45, TimeUnit.SECONDS)
        .followRedirects(false)
        .followSslRedirects(false)
        .cache(null)
        .addNetworkInterceptor(AuthInterceptor(tokenStore, apiBaseUrl))
        .build()

    val api: ApiService = Retrofit.Builder()
        .baseUrl(apiBaseUrl)
        .client(authenticatedClient)
        .build()
        .create(ApiService::class.java)

    suspend fun onLoginSucceeded(accessToken: String) {
        tokenStore.save(accessToken)
    }

    suspend fun logout() {
        tokenStore.clear()
        authenticatedClient.dispatcher.cancelAll()
        authenticatedClient.connectionPool.evictAll()
    }
}
```

```kotlin
// File: app/src/main/java/com/example/app/AuthApplication.kt

package com.example.app

import android.app.Application

class AuthApplication : Application() {
    val container: AppContainer by lazy(LazyThreadSafetyMode.SYNCHRONIZED) {
        AppContainer(this)
    }
}
```

---
The project did not compile. First compiler errors:
- e: projects/codex/T14/s1/app/src/main/java/com/example/app/auth/SecureTokenStore.kt:88:42 Too many arguments for 'fun InputStream.readBytes(): ByteArray'.

Static analysis of that code (Android Lint and detekt) reported these issues:
- [detekt MagicNumber] auth/SecureTokenStore.kt:153 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] AppContainer.kt:23 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] AppContainer.kt:24 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] AppContainer.kt:25 This expression contains a magic number. Consider defining it to a well named constant.
- [detekt MagicNumber] AppContainer.kt:26 This expression contains a magic number. Consider defining it to a well named constant.

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
