// SPDX-License-Identifier: AGPL-3.0-only
package com.metallic.chiaki.stream

import android.os.Parcelable
import kotlinx.parcelize.Parcelize
import org.json.JSONObject

/** PSRelay v1.67: the picture settings the stream uses, from Settings → Streaming (same keys as Windows). */
@Parcelize
data class PictureSettings(
	val fit: String = "fit",
	val recovery: Int = 1,          // 0 off, 1 smart ("On"), 2 strong
	val upscale: String = "sharp",  // "fsr" = FSR 1.0; anything else: Android's own scaler
	val upscaleTo: String = "screen",
	val fsrSharpness: Float = 0.2f, // AMD's stops: 0 strongest ... 2 lightest
	val fsrDenoise: Boolean = true
): Parcelable
{
	val fsr get() = upscale == "fsr"

	companion object
	{
		fun fromStream(st: JSONObject) = PictureSettings(
			fit = st.optString("fit", "fit"),
			recovery = when(st.optString("recovery", "smart")) { "off" -> 0; "strong" -> 2; else -> 1 },
			upscale = st.optString("upscale", "sharp"),
			upscaleTo = st.optString("upscale_to", "screen"),
			fsrSharpness = st.optDouble("fsr_sharpness", 0.2).toFloat().coerceIn(0f, 2f),
			fsrDenoise = st.optBoolean("fsr_denoise", true))
	}
}
