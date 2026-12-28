package com.jamal.omni

import android.app.Activity
import android.os.Bundle
import android.widget.*

class MainActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val layout = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(48,48,48,48) }
        val title = TextView(this).apply { text = "OMNI\nOne Mind, Many Instruments"; textSize = 24f }
        val output = TextView(this).apply { text = "OMNI ready." }
        val input = EditText(this).apply { hint = "Ask OMNI..." }
        val send = Button(this).apply { text = "Send"; setOnClickListener {
            // TODO: call Gemini/Grok provider; keys from encrypted storage only.
            output.text = "You said: ${input.text}"; input.text.clear()
        } }
        layout.addView(title); layout.addView(output); layout.addView(input); layout.addView(send)
        setContentView(layout)
    }
}
