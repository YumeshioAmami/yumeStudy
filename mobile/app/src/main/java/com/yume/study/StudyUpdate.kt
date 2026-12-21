package com.yume.study

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject
import java.util.concurrent.TimeUnit

internal object StudyUpdate {
    private const val manifest = "https://yumeshio.cn/uploads/yumestudy-app/latest.json"
    const val downloads = "https://yumeshio.cn/uploads/yumestudy-app/index.html"
    private val client = OkHttpClient.Builder().callTimeout(8, TimeUnit.SECONDS).build()

    suspend fun check(current: Long): String? = withContext(Dispatchers.IO) {
        val request = Request.Builder().url(manifest).header("Cache-Control", "no-cache").build()
        client.newCall(request).execute().use { response ->
            check(response.isSuccessful)
            val android = JSONObject(requireNotNull(response.body).string()).getJSONObject("android")
            android.getString("version_name").takeIf { android.getLong("version_code") > current }
        }
    }
}
