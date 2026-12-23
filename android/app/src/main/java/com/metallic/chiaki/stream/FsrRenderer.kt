// SPDX-License-Identifier: AGPL-3.0-only
package com.metallic.chiaki.stream

import android.graphics.SurfaceTexture
import android.opengl.EGL14
import android.opengl.EGLConfig
import android.opengl.EGLContext
import android.opengl.EGLDisplay
import android.opengl.EGLSurface
import android.opengl.GLES11Ext
import android.opengl.GLES20
import android.os.Handler
import android.os.HandlerThread
import android.os.Process
import android.util.Log
import android.view.Surface
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.Locale
import java.util.concurrent.CountDownLatch
import kotlin.math.pow

/**
 * PSRelay v1.67: FSR 1.0 on Android, as the Windows engine does it.
 *
 * The hardware decoder draws into a SurfaceTexture instead of the screen. Each
 * new picture is drawn with OpenGL ES in three passes:
 *  1. a copy from the decoder's picture to a texture exactly the stream's size
 *     (the decoder's buffer can be larger, e.g. 1088 lines for 1080p), which
 *     also smooths the bands in dark gradients (v2.31);
 *  2. EASU, FSR's edge-aware upscaler, to the output size, only when the output
 *     is larger than the stream (as on Windows);
 *  3. RCAS, FSR's sharpener, onto the screen.
 * The output size is the TV's real resolution (e.g. 4K) via SurfaceHolder
 * .setFixedSize, so EASU really upscales instead of Android's scaler.
 * Passes 2 and 3 are the Windows engine's shader code unchanged (FsrShaders).
 *
 * Nothing waits for the screen's refresh (swap interval 0): a picture is drawn
 * the moment the decoder hands it over.
 *
 * v2.32: if the GPU can't keep up (SlowDraws), FSR goes off for the rest of the
 * stream, as on Windows: one plain copy to the screen, on the same surfaces, so
 * the decoder isn't touched and the picture doesn't stop.
 */
class FsrRenderer(private val videoW: Int, private val videoH: Int, sharpnessStops: Float, private val denoise: Boolean,
	fps: Int, private val onTooSlow: () -> Unit)
{
	companion object
	{
		private const val TAG = "PSRelay"

		/** The output size for FSR: the screen's real size, capped by Settings → Upscale to, never below the stream. */
		fun outputSize(videoW: Int, videoH: Int, screenW: Int, screenH: Int, upscaleTo: String): Pair<Int, Int>
		{
			val screenLines = minOf(screenW, screenH).let { if(it <= 0) videoH else it } // a landscape TV's height
			val cap = when(upscaleTo) { "1440", "2160" -> 1440; else -> screenLines } /* v1.91: 4K removed, a saved 4K is 2K */
			val outH = minOf(screenLines, cap).coerceAtLeast(videoH)
			val outW = (outH.toLong() * videoW / videoH).toInt()
			return Pair(outW, outH)
		}

		private const val VERT = """
attribute vec2 aPos;
varying vec2 vUv;
void main() { vUv = aPos * 0.5 + 0.5; gl_Position = vec4(aPos, 0.0, 1.0); }
"""
		// v2.31: the copy also debands, as Windows does since v2.20 (libplacebo's
		// deband: radius 16, threshold 0.003, no grain). A dark 8-bit gradient
		// arrives as flat steps, and RCAS sharpens their edges. Four points
		// around the pixel, at a random angle and distance, are averaged, and the
		// average is used only where it is within 3/4 of an 8-bit step of the
		// pixel, so edges and texture stay. The result falls between two 8-bit
		// values, so it is dithered by up to half a step or it would round back
		// to the same bands. The pattern is the same every frame: no shimmer.
		// noise(g.yx), not a shifted noise(g): shifting only adds a constant, which
		// tied the angle, distance and dither together and left half of it out.
		private const val FRAG_COPY = """#extension GL_OES_EGL_image_external : require
precision highp float;
uniform samplerExternalOES tex;
uniform mat4 uTex;
uniform vec2 pt;
varying vec2 vUv;
vec3 px(vec2 uv) { return texture2D(tex, (uTex * vec4(clamp(uv, 0.0, 1.0), 0.0, 1.0)).xy).rgb; }
float noise(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
void main() {
  vec2 g = gl_FragCoord.xy;
  float angle = 6.2831853 * noise(g);
  vec2 o = 16.0 * noise(g.yx) * vec2(cos(angle), sin(angle));
  vec2 q = vec2(-o.y, o.x) * pt;
  o *= pt;
  vec3 c = px(vUv);
  vec3 avg = 0.25 * (px(vUv + o) + px(vUv - o) + px(vUv + q) + px(vUv - q));
  c = mix(avg, c, step(vec3(0.003), abs(c - avg)));
  gl_FragColor = vec4(c + (noise(g + vec2(5.0, 3.0)) - 0.5) / 255.0, 1.0);
}
"""
		private const val FRAG_PLAIN = """#extension GL_OES_EGL_image_external : require
precision highp float;
uniform samplerExternalOES tex;
uniform mat4 uTex;
varying vec2 vUv;
void main() { gl_FragColor = texture2D(tex, (uTex * vec4(vUv, 0.0, 1.0)).xy); }
"""
		// libplacebo's names for the hooked picture, so the Windows shader code runs as is.
		private const val PRELUDE = """precision highp float;
uniform sampler2D tex;
uniform vec2 size;
uniform vec2 pt;
varying vec2 vUv;
#define HOOKED_tex(p) texture2D(tex, (p))
#define HOOKED_texOff(o) texture2D(tex, vUv + (o) * pt)
#define HOOKED_pos vUv
#define HOOKED_size size
#define HOOKED_pt pt
"""
		private const val MAIN = "\nvoid main() { gl_FragColor = hook(); }\n"

		fun easuSource() = PRELUDE + FsrShaders.EASU + MAIN

		/** RCAS with Windows' settings: SHARPNESS = 2^-stops (AMD's convention), DENOISE = the grain filter. */
		fun rcasSource(sharpnessStops: Float, denoise: Boolean) =
			PRELUDE + String.format(Locale.US, "#define SHARPNESS %.6f\n#define DENOISE %d\n", 2.0.pow(-sharpnessStops.toDouble()), if(denoise) 1 else 0) +
				FsrShaders.RCAS + MAIN
	}

	private val sharpness = sharpnessStops
	private val thread = HandlerThread("PSRelay picture", Process.THREAD_PRIORITY_URGENT_DISPLAY).also { it.start() }
	private val handler = Handler(thread.looper)

	private var display: EGLDisplay = EGL14.EGL_NO_DISPLAY
	private var context: EGLContext = EGL14.EGL_NO_CONTEXT
	private var eglSurface: EGLSurface = EGL14.EGL_NO_SURFACE
	private var surfaceTexture: SurfaceTexture? = null
	private var input: Surface? = null
	private var oesTex = 0
	private var srcTex = 0
	private var srcFbo = 0
	private var easuTex = 0
	private var easuFbo = 0
	private var copyProg = 0
	private var easuProg = 0
	private var rcasProg = 0
	private var plainProg = 0
	private var outW = 0
	private var outH = 0
	private var upscale = false
	private val texMatrix = FloatArray(16)
	private val quad = ByteBuffer.allocateDirect(8 * 4).order(ByteOrder.nativeOrder()).asFloatBuffer().apply {
		put(floatArrayOf(-1f, -1f, 1f, -1f, -1f, 1f, 1f, 1f)); position(0)
	}
	private var drawn = 0
	private var statsSince = 0L
	private var drawMsSum = 0.0
	private var drawMsMax = 0.0
	private val slowDraws = SlowDraws(fps)
	private var plain = false // too slow for FSR: stays off when the surface comes back (Home and back)

	/** Blocking. The surface for the decoder to draw into, or null if FSR can't run on this device (then the decoder draws straight to the screen). */
	fun attach(output: Surface, width: Int, height: Int): Surface? = onRenderThread { setup(output, width, height) }

	/** Blocking. Call after the decoder has stopped drawing into the surface. */
	fun detach() = onRenderThread { teardown() }

	fun release()
	{
		detach()
		thread.quitSafely()
	}

	private fun <T> onRenderThread(block: () -> T): T
	{
		val latch = CountDownLatch(1)
		var result: Result<T>? = null
		handler.post { result = runCatching(block); latch.countDown() }
		latch.await()
		return result!!.getOrThrow()
	}

	private fun setup(output: Surface, width: Int, height: Int): Surface?
	{
		teardown()
		try
		{
			display = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY)
			val version = IntArray(2)
			check(EGL14.eglInitialize(display, version, 0, version, 1)) { "eglInitialize" }
			val configs = arrayOfNulls<EGLConfig>(1)
			val count = IntArray(1)
			val attribs = intArrayOf(
				EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8, EGL14.EGL_BLUE_SIZE, 8,
				EGL14.EGL_RENDERABLE_TYPE, EGL14.EGL_OPENGL_ES2_BIT, EGL14.EGL_SURFACE_TYPE, EGL14.EGL_WINDOW_BIT,
				EGL14.EGL_NONE)
			check(EGL14.eglChooseConfig(display, attribs, 0, configs, 0, 1, count, 0) && count[0] > 0) { "no EGL config" }
			context = EGL14.eglCreateContext(display, configs[0], EGL14.EGL_NO_CONTEXT, intArrayOf(EGL14.EGL_CONTEXT_CLIENT_VERSION, 2, EGL14.EGL_NONE), 0)
			check(context != EGL14.EGL_NO_CONTEXT) { "eglCreateContext" }
			eglSurface = EGL14.eglCreateWindowSurface(display, configs[0], output, intArrayOf(EGL14.EGL_NONE), 0)
			check(eglSurface != EGL14.EGL_NO_SURFACE) { "eglCreateWindowSurface" }
			check(EGL14.eglMakeCurrent(display, eglSurface, eglSurface, context)) { "eglMakeCurrent" }
			EGL14.eglSwapInterval(display, 0)

			outW = width
			outH = height
			upscale = outW > videoW || outH > videoH // EASU's //!WHEN on Windows
			copyProg = program(VERT, FRAG_COPY)
			rcasProg = program(VERT, rcasSource(sharpness, denoise))
			if(upscale)
				easuProg = program(VERT, easuSource())
			plainProg = program(VERT, FRAG_PLAIN) // now, not when the GPU is already behind

			val t = IntArray(1)
			GLES20.glGenTextures(1, t, 0)
			oesTex = t[0]
			GLES20.glBindTexture(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, oesTex)
			// Nearest (v2.17): a 1080p stream decodes into a 1088-row buffer and
			// SurfaceTexture's crop also pulls each edge in by a row, so 1078
			// source rows are spread over the 1080 copy rows and most land
			// between two source rows; linear filtering mixed each pair and
			// softened the picture before FSR. Nearest takes one source row per
			// row: the top and bottom rows are left out and one row is shown
			// twice at about 1/4 and 3/4 height (where linear blurred most).
			// Typical crop; it can differ by device.
			oesFilter(if(plain && upscale) GLES20.GL_LINEAR else GLES20.GL_NEAREST)
			GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE)
			GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE)
			target(videoW, videoH).let { srcTex = it.first; srcFbo = it.second }
			if(upscale)
				target(outW, outH).let { easuTex = it.first; easuFbo = it.second }

			val st = SurfaceTexture(oesTex)
			st.setDefaultBufferSize(videoW, videoH)
			st.setOnFrameAvailableListener({ draw() }, handler)
			surfaceTexture = st
			input = Surface(st)
			statsSince = System.nanoTime()
			drawn = 0
			drawMsSum = 0.0
			drawMsMax = 0.0
			Log.i(TAG, String.format(Locale.US, "PSRelay FSR 1.0: %dx%d -> %dx%d (%s), sharpening %.2f stops, grain filter %s",
				videoW, videoH, outW, outH, if(plain) "off, too slow earlier in this stream" else if(upscale) "EASU + RCAS" else "RCAS only, nothing to upscale", sharpness, if(denoise) "on" else "off"))
			return input
		}
		catch(e: Exception)
		{
			Log.e(TAG, "PSRelay FSR 1.0 can't run here, the picture goes straight to the screen: ${e.message}")
			teardown()
			return null
		}
	}

	private fun draw()
	{
		val st = surfaceTexture ?: return
		try
		{
			st.updateTexImage()
			st.getTransformMatrix(texMatrix)
			if(plain)
			{
				decoded(plainProg, 0, outW, outH)
				EGL14.eglSwapBuffers(display, eglSurface)
				return
			}
			val began = System.nanoTime()

			// 1. the decoder's picture, exactly the stream's size
			GLES20.glUseProgram(copyProg)
			GLES20.glUniform2f(GLES20.glGetUniformLocation(copyProg, "pt"), 1f / videoW, 1f / videoH)
			decoded(copyProg, srcFbo, videoW, videoH)

			// 2. EASU to the output size
			var last = srcTex
			if(upscale)
			{
				GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, easuFbo)
				GLES20.glViewport(0, 0, outW, outH)
				pass(easuProg, srcTex, videoW, videoH)
				last = easuTex
			}

			// 3. RCAS onto the screen
			GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0)
			GLES20.glViewport(0, 0, outW, outH)
			pass(rcasProg, last, outW, outH)
			// Wait for the GPU, to time it. The screen can't show the picture
			// before that anyway, and this thread has nothing else to do.
			GLES20.glFinish()
			val drawMs = (System.nanoTime() - began) / 1e6
			EGL14.eglSwapBuffers(display, eglSurface)

			if(slowDraws.add(drawMs))
			{
				plain = true
				if(upscale)
					oesFilter(GLES20.GL_LINEAR) // it does the enlarging now
				Log.w(TAG, String.format(Locale.US, "PSRelay FSR 1.0: too slow here (%.1f ms a picture), off for this stream", drawMs))
				onTooSlow()
			}

			drawn++
			drawMsSum += drawMs
			drawMsMax = maxOf(drawMsMax, drawMs)
			val now = System.nanoTime()
			if(now - statsSince > 5_000_000_000L)
			{
				Log.i(TAG, String.format(Locale.US, "PSRelay FSR 1.0: %.1f pictures/s drawn, %.1f ms each (worst %.1f ms)",
					drawn * 1e9 / (now - statsSince), drawMsSum / drawn, drawMsMax))
				drawn = 0
				drawMsSum = 0.0
				drawMsMax = 0.0
				statsSince = now
			}
		}
		catch(e: Exception)
		{
			Log.e(TAG, "PSRelay FSR draw failed: ${e.message}")
		}
	}

	/** The decoder's picture, drawn with prog into fbo (0 = the screen). */
	private fun decoded(prog: Int, fbo: Int, w: Int, h: Int)
	{
		GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, fbo)
		GLES20.glViewport(0, 0, w, h)
		GLES20.glUseProgram(prog)
		GLES20.glActiveTexture(GLES20.GL_TEXTURE0)
		GLES20.glBindTexture(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, oesTex)
		GLES20.glUniform1i(GLES20.glGetUniformLocation(prog, "tex"), 0)
		GLES20.glUniformMatrix4fv(GLES20.glGetUniformLocation(prog, "uTex"), 1, false, texMatrix, 0)
		quad(prog)
	}

	private fun oesFilter(filter: Int)
	{
		GLES20.glBindTexture(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, oesTex)
		GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_MIN_FILTER, filter)
		GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_MAG_FILTER, filter)
	}

	private fun pass(prog: Int, tex: Int, w: Int, h: Int)
	{
		GLES20.glUseProgram(prog)
		GLES20.glActiveTexture(GLES20.GL_TEXTURE0)
		GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, tex)
		GLES20.glUniform1i(GLES20.glGetUniformLocation(prog, "tex"), 0)
		GLES20.glUniform2f(GLES20.glGetUniformLocation(prog, "size"), w.toFloat(), h.toFloat())
		GLES20.glUniform2f(GLES20.glGetUniformLocation(prog, "pt"), 1f / w, 1f / h)
		quad(prog)
	}

	private fun quad(prog: Int)
	{
		val loc = GLES20.glGetAttribLocation(prog, "aPos")
		GLES20.glEnableVertexAttribArray(loc)
		GLES20.glVertexAttribPointer(loc, 2, GLES20.GL_FLOAT, false, 0, quad)
		GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4)
	}

	/** An RGBA texture and a framebuffer drawing into it. Sampled at texel centres only, so nearest filtering. */
	private fun target(w: Int, h: Int): Pair<Int, Int>
	{
		val t = IntArray(1)
		GLES20.glGenTextures(1, t, 0)
		GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, t[0])
		GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGBA, w, h, 0, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, null)
		GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_NEAREST)
		GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_NEAREST)
		GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE)
		GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE)
		val f = IntArray(1)
		GLES20.glGenFramebuffers(1, f, 0)
		GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, f[0])
		GLES20.glFramebufferTexture2D(GLES20.GL_FRAMEBUFFER, GLES20.GL_COLOR_ATTACHMENT0, GLES20.GL_TEXTURE_2D, t[0], 0)
		check(GLES20.glCheckFramebufferStatus(GLES20.GL_FRAMEBUFFER) == GLES20.GL_FRAMEBUFFER_COMPLETE) { "framebuffer ${w}x$h incomplete" }
		GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0)
		return Pair(t[0], f[0])
	}

	private fun program(vert: String, frag: String): Int
	{
		fun shader(type: Int, src: String): Int
		{
			val s = GLES20.glCreateShader(type)
			GLES20.glShaderSource(s, src)
			GLES20.glCompileShader(s)
			val ok = IntArray(1)
			GLES20.glGetShaderiv(s, GLES20.GL_COMPILE_STATUS, ok, 0)
			if(ok[0] == 0)
			{
				val info = GLES20.glGetShaderInfoLog(s)
				GLES20.glDeleteShader(s)
				throw IllegalStateException("shader didn't compile: $info")
			}
			return s
		}
		val p = GLES20.glCreateProgram()
		GLES20.glAttachShader(p, shader(GLES20.GL_VERTEX_SHADER, vert))
		GLES20.glAttachShader(p, shader(GLES20.GL_FRAGMENT_SHADER, frag))
		GLES20.glLinkProgram(p)
		val ok = IntArray(1)
		GLES20.glGetProgramiv(p, GLES20.GL_LINK_STATUS, ok, 0)
		check(ok[0] != 0) { "shader didn't link: ${GLES20.glGetProgramInfoLog(p)}" }
		return p
	}

	private fun teardown()
	{
		surfaceTexture?.setOnFrameAvailableListener(null)
		input?.release()
		input = null
		surfaceTexture?.release()
		surfaceTexture = null
		if(display != EGL14.EGL_NO_DISPLAY && context != EGL14.EGL_NO_CONTEXT)
		{
			if(eglSurface != EGL14.EGL_NO_SURFACE)
				EGL14.eglMakeCurrent(display, eglSurface, eglSurface, context)
			val textures = intArrayOf(oesTex, srcTex, easuTex).filter { it != 0 }.toIntArray()
			if(textures.isNotEmpty()) GLES20.glDeleteTextures(textures.size, textures, 0)
			val fbos = intArrayOf(srcFbo, easuFbo).filter { it != 0 }.toIntArray()
			if(fbos.isNotEmpty()) GLES20.glDeleteFramebuffers(fbos.size, fbos, 0)
			for(p in intArrayOf(copyProg, easuProg, rcasProg, plainProg)) if(p != 0) GLES20.glDeleteProgram(p)
			EGL14.eglMakeCurrent(display, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT)
		}
		if(eglSurface != EGL14.EGL_NO_SURFACE) EGL14.eglDestroySurface(display, eglSurface)
		if(context != EGL14.EGL_NO_CONTEXT) EGL14.eglDestroyContext(display, context)
		eglSurface = EGL14.EGL_NO_SURFACE
		context = EGL14.EGL_NO_CONTEXT
		oesTex = 0; srcTex = 0; srcFbo = 0; easuTex = 0; easuFbo = 0
		copyProg = 0; easuProg = 0; rcasProg = 0; plainProg = 0
	}
}
