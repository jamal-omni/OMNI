package com.jamal.omni

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.os.Bundle
import android.speech.RecognizerIntent
import android.speech.tts.TextToSpeech
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.text.InputType
import android.util.Base64
import android.view.Gravity
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.KeyStore
import java.util.Locale
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * OMNI Android companion (starter — see README.md for honest status).
 *
 * Dark/cyan OMNI branding, chat input, push-to-talk voice button
 * (system speech recognizer; mic permission asked only on first tap),
 * optional spoken replies, and Gemini REST chat. The user's own Gemini
 * API key is entered in-app and stored AES/GCM-encrypted with a
 * non-exportable Android KeyStore key — never in source, never plain.
 */
class MainActivity : Activity(), TextToSpeech.OnInitListener {

    private lateinit var transcript: TextView
    private lateinit var scroll: ScrollView
    private lateinit var input: EditText
    private lateinit var status: TextView
    private lateinit var speakReplies: CheckBox
    private var tts: TextToSpeech? = null
    private var ttsReady = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        tts = TextToSpeech(this, this)

        val bg = Color.parseColor("#050B14")
        val surface = Color.parseColor("#0B1B2E")
        val cyan = Color.parseColor("#00E5FF")
        val textColor = Color.parseColor("#E6F7FF")
        val muted = Color.parseColor("#8FB8CC")

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(40, 48, 40, 40)
            setBackgroundColor(bg)
        }
        root.addView(TextView(this).apply {
            text = "OMNI"; textSize = 34f; setTextColor(cyan)
            gravity = Gravity.CENTER_HORIZONTAL
        })
        root.addView(TextView(this).apply {
            text = "One Mind, Many Instruments"; textSize = 14f
            setTextColor(muted); gravity = Gravity.CENTER_HORIZONTAL
        })

        status = TextView(this).apply {
            textSize = 13f; setTextColor(muted)
            text = if (SecureKeyStore.load(this@MainActivity) != null)
                "Gemini key saved on this device."
            else "Paste your Gemini API key below, then tap Save key."
        }
        root.addView(status)

        val keyField = EditText(this).apply {
            hint = "Gemini API key (stored encrypted on device)"
            inputType = InputType.TYPE_CLASS_TEXT or
                    InputType.TYPE_TEXT_VARIATION_PASSWORD
            setTextColor(textColor); setHintTextColor(muted)
            setBackgroundColor(surface)
        }
        val saveKey = Button(this).apply {
            text = "Save key"; setTextColor(bg); setBackgroundColor(cyan)
            setOnClickListener {
                val key = keyField.text.toString().trim()
                if (key.isEmpty()) {
                    status.text = "Enter a key first."
                } else {
                    try {
                        SecureKeyStore.save(this@MainActivity, key)
                        keyField.text.clear()
                        status.text = "Key saved (encrypted, this device only)."
                    } catch (e: Exception) {
                        status.text = "Key save failed."
                    }
                }
            }
        }
        root.addView(keyField); root.addView(saveKey)
        root.addView(Button(this).apply {
            text = "Delete saved key"
            setOnClickListener {
                status.text = try {
                    SecureKeyStore.delete(this@MainActivity)
                    keyField.text.clear()
                    "Saved key deleted from this device."
                } catch (e: Exception) { "Key deletion failed." }
            }
        })
        root.addView(TextView(this).apply {
            text = "Send uploads text to Google Gemini. System speech may use cloud processing. Avoid sensitive information."
            setTextColor(muted)
        })

        transcript = TextView(this).apply {
            text = "OMNI ready. Ask me anything.\n"
            textSize = 16f; setTextColor(textColor)
        }
        scroll = ScrollView(this).apply {
            setBackgroundColor(surface)
            addView(transcript)
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f)
        }
        root.addView(scroll)

        speakReplies = CheckBox(this).apply {
            text = "Speak replies"; setTextColor(textColor)
        }
        root.addView(speakReplies)

        input = EditText(this).apply {
            hint = "Ask OMNI..."
            setTextColor(textColor); setHintTextColor(muted)
            setBackgroundColor(surface)
        }
        val send = Button(this).apply {
            text = "Send to Gemini"; setTextColor(bg); setBackgroundColor(cyan)
            setOnClickListener { submit(input.text.toString()) }
        }
        val voice = Button(this).apply {
            text = "Voice"; setTextColor(cyan); setBackgroundColor(surface)
            setOnClickListener {
                android.app.AlertDialog.Builder(this@MainActivity)
                    .setTitle("System speech recognition")
                    .setMessage("Your device speech service may process recordings online. Continue only with consent of nearby speakers. Review text before sending to Gemini.")
                    .setNegativeButton("Cancel", null)
                    .setPositiveButton("Continue") { _, _ -> startVoiceInput() }
                    .show()
            }
        }
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            addView(input, LinearLayout.LayoutParams(0,
                LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            addView(voice); addView(send)
        }
        root.addView(row)
        setContentView(root)
    }

    private fun append(who: String, text: String) {
        transcript.append("\n$who: $text\n")
        scroll.post { scroll.fullScroll(ScrollView.FOCUS_DOWN) }
    }

    private fun submit(raw: String) {
        val prompt = raw.trim()
        if (prompt.isEmpty()) return
        input.text.clear()
        append("You", prompt)
        val key = SecureKeyStore.load(this)
        if (key == null) {
            append("OMNI", "No Gemini key saved yet — paste one above and tap Save key.")
            return
        }
        status.text = "Thinking..."
        Thread {
            val reply = try {
                GeminiRest.chat(key, prompt)
            } catch (e: Exception) {
                "Request failed (details withheld for privacy)."
            }
            runOnUiThread {
                status.text = "Ready."
                append("OMNI", reply)
                if (speakReplies.isChecked && ttsReady) {
                    tts?.speak(reply, TextToSpeech.QUEUE_FLUSH, null, "omni-reply")
                }
            }
        }.start()
    }

    private fun startVoiceInput() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) !=
            PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1)
            return
        }
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PROMPT, "Speak to OMNI")
            putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
            // EXTRA_LANGUAGE omitted: recognizer uses device language.
        }
        try {
            @Suppress("DEPRECATION")
            startActivityForResult(intent, 2)
        } catch (e: Exception) {
            append("OMNI", "No speech recognizer available on this device.")
        }
    }

    @Deprecated("Starter uses the simple result API; a full project should use the Activity Result API.")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == 2 && resultCode == RESULT_OK) {
            val heard = data?.getStringArrayListExtra(
                RecognizerIntent.EXTRA_RESULTS)?.firstOrNull()
            if (!heard.isNullOrBlank()) input.setText(heard)
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int,
            permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 1 && grantResults.firstOrNull() ==
            PackageManager.PERMISSION_GRANTED) {
            startVoiceInput()
        } else if (requestCode == 1) {
            status.text = "Microphone permission denied; typing still works."
        }
    }

    override fun onInit(statusCode: Int) {
        ttsReady = statusCode == TextToSpeech.SUCCESS
        if (ttsReady) tts?.language = Locale.getDefault()
    }

    override fun onDestroy() {
        tts?.shutdown()
        super.onDestroy()
    }
}

/** AES/GCM encryption backed by a non-exportable Android KeyStore key. */
object SecureKeyStore {
    private const val ALIAS = "omni_gemini_key"
    private const val PREFS = "omni_secure"
    private const val ENTRY = "gemini_key_encrypted"

    private fun secretKey(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getEntry(ALIAS, null) as? KeyStore.SecretKeyEntry)?.let {
            return it.secretKey
        }
        val generator = KeyGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(KeyGenParameterSpec.Builder(ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .build())
        return generator.generateKey()
    }

    fun save(context: Context, apiKey: String) {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, secretKey())
        val stored = Base64.encodeToString(cipher.iv, Base64.NO_WRAP) + ":" +
            Base64.encodeToString(
                cipher.doFinal(apiKey.toByteArray(Charsets.UTF_8)), Base64.NO_WRAP)
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putString(ENTRY, stored).commit().also { check(it) }
    }

    fun delete(context: Context) {
        check(context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().remove(ENTRY).commit())
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        if (store.containsAlias(ALIAS)) store.deleteEntry(ALIAS)
    }

    fun load(context: Context): String? {
        val stored = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getString(ENTRY, null) ?: return null
        return try {
            val parts = stored.split(":", limit = 2)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, secretKey(),
                GCMParameterSpec(128, Base64.decode(parts[0], Base64.NO_WRAP)))
            String(cipher.doFinal(Base64.decode(parts[1], Base64.NO_WRAP)),
                Charsets.UTF_8)
        } catch (e: Exception) {
            null // e.g. key invalidated; user simply re-enters it
        }
    }
}

/** Minimal Gemini REST client (generateContent); key sent as header only. */
object GeminiRest {
    private const val MODEL = "gemini-flash-latest"

    fun chat(apiKey: String, prompt: String): String {
        val url = URL("https://generativelanguage.googleapis.com/v1beta/" +
            "models/$MODEL:generateContent")
        val conn = (url.openConnection() as HttpURLConnection).apply {
            instanceFollowRedirects = false
            requestMethod = "POST"
            connectTimeout = 15_000; readTimeout = 30_000
            setRequestProperty("Content-Type", "application/json")
            setRequestProperty("x-goog-api-key", apiKey)
            doOutput = true
        }
        val body = JSONObject().put("contents", JSONArray().put(
            JSONObject().put("parts", JSONArray().put(
                JSONObject().put("text", prompt)))))
        try {
            conn.outputStream.use { it.write(body.toString().toByteArray()) }
            if (conn.responseCode !in 200..299) return "Gemini request failed (HTTP ${conn.responseCode})."
            val text = conn.inputStream.bufferedReader().use { reader ->
                val buf = CharArray(4096)
                val out = StringBuilder()
                while (true) {
                    val count = reader.read(buf)
                    if (count < 0) break
                    check(out.length + count <= 4 * 1024 * 1024)
                    out.append(buf, 0, count)
                }
                out.toString()
            }
            return JSONObject(text).getJSONArray("candidates").getJSONObject(0)
                .getJSONObject("content").getJSONArray("parts")
                .getJSONObject(0).getString("text").trim()
        } finally {
            conn.disconnect()
        }
    }
}
