// PSRelay engine: the game, blurred, behind the Control Center (v2.35).
//
// The console's own text (menus, subtitles, a HUD) showed through the Control
// Center and mixed with its words. While the menu is open the game is drawn
// as frosted glass: halved, shrunk with a wide Gaussian filter, enlarged part
// of the way with another, then to the window. Each step only reads the small
// picture before it. That takes the place of debanding, upscaling and
// sharpening, so a frame takes less drawing with the menu open than closed.
// Only libplacebo here, no Windows calls.
#pragma once
#include <math.h>
#include <libplacebo/renderer.h>

// The steps' heights, relative to the picture, so the blur looks the same in
// a small window and on a 4K screen.
#define CC_BLUR_STEPS 3
static const int cc_blur_rows[CC_BLUR_STEPS] = {
	540, // 1080p halved: every pixel counts, so small moving text doesn't flicker
	36,  // the blur itself: fewer rows, more blur
	270, // smooth enough here that plain bilinear can do the rest
};
// How wide the shrinking Gaussian is: wide enough that the picture doesn't
// crawl as the game moves. 2 x this x the ratio (15) must round up to an even
// number: libplacebo 6 drew stripes for the others (2.75 and 54 rows: 55).
#define CC_BLUR_WIDTH 2.8f
#define CC_BLUR_SATURATION 1.4f // blurring greys the colours; this brings them back
// Bright pictures are held down so the menu's words read over them, and dark
// ones lifted a little so they still look like glass (cc_build's dim relies on it).
#define CC_BLUR_WHITE 0.55f
#define CC_BLUR_WHITE_HDR 0.8f   // the same in PQ, whose scale is steeper
#define CC_BLUR_GAMMA 1.25f

static pl_renderer cc_blur_small[CC_BLUR_STEPS]; // one each, so none rebuilds its filter every frame
static pl_tex cc_blur_tex[CC_BLUR_STEPS];

// Draws img into target, blurred. amount: 0 to 1, how far it has faded in.
// base: the stream's own settings (scaling, colour, dithering, timing).
// False: draw the picture as usual.
static bool cc_blur_draw(pl_log log, pl_gpu gpu, pl_renderer main, const struct pl_frame *img,
		const struct pl_frame *target, const struct pl_render_params *base, float amount)
{
	pl_fmt fmt = pl_find_named_fmt(gpu, "rgba16f"); // 8 bits would band, and HDR needs more
	if(!fmt)
		return false;
	float aspect = fabsf(pl_rect_w(img->crop) / pl_rect_h(img->crop));
	struct pl_filter_config gauss = pl_filter_gaussian;
	gauss.blur = CC_BLUR_WIDTH;
	struct pl_color_adjustment richer = pl_color_adjustment_neutral;
	richer.saturation = CC_BLUR_SATURATION;
	// Held down in the screen's own colours: an HDR picture on a normal screen
	// is tone mapped first, or that would brighten it again.
	bool hdr_out = pl_color_transfer_is_hdr(target->color.transfer);
	struct pl_color_adjustment darker = pl_color_adjustment_neutral;
	darker.contrast = hdr_out ? CC_BLUR_WHITE_HDR : CC_BLUR_WHITE;
	darker.gamma = CC_BLUR_GAMMA;
	if(base->color_adjustment) // Vivid's own contrast, added by the last draw
		darker.contrast /= base->color_adjustment->contrast;
	struct pl_render_params p = pl_render_fast_params;
	p.info_callback = base->info_callback;
	p.disable_linear_scaling = true; // blurred in linear light, white text glows
	struct pl_frame small[CC_BLUR_STEPS];
	for(int i = 0; i < CC_BLUR_STEPS; i++)
	{
		if(!cc_blur_small[i])
			cc_blur_small[i] = pl_renderer_create(log, gpu);
		int w = (int)ceilf(cc_blur_rows[i] * aspect);
		if(!cc_blur_small[i] || !pl_tex_recreate(gpu, &cc_blur_tex[i], pl_tex_params(.w = w, .h = cc_blur_rows[i],
				.format = fmt, .renderable = true, .sampleable = true, .blit_dst = true)))
			return false;
		small[i] = (struct pl_frame) {
			.num_planes = 1,
			.planes = {{ .texture = cc_blur_tex[i], .components = 4, .component_mapping = {0, 1, 2, 3} }},
			.repr = pl_color_repr_rgb,
			.color = hdr_out ? img->color : target->color,
			.crop = { 0, 0, (float)w, (float)cc_blur_rows[i] },
		};
		p.color_adjustment = i == 0 ? &richer : i == 1 ? &darker : NULL;
		p.peak_detect_params = i ? NULL : base->peak_detect_params;
		p.downscaler = i ? &gauss : NULL;
		p.upscaler = i ? &pl_filter_gaussian : NULL;
		if(!pl_render_image(cc_blur_small[i], i ? &small[i - 1] : img, &small[i], &p))
			return false;
	}
	const struct pl_frame *blurred = &small[CC_BLUR_STEPS - 1];
	p = *base;
	p.upscaler = NULL; // bilinear
	p.sigmoid_params = NULL;
	p.disable_linear_scaling = true;
	p.deband_params = NULL;
	p.dither_params = &pl_dither_default_params; // smooth gradients show 8-bit steps without it
	p.hooks = NULL;
	p.num_hooks = 0;
	if(amount >= 1)
		return pl_render_image(main, blurred, target, &p);
	// Fading: the sharp and the blurred picture, mixed as frame generation mixes two frames.
	static uint64_t sig = 1ull << 63; // never a stream frame's
	sig += 2;
	p.frame_mixer = &pl_filter_triangle;
	const struct pl_frame *frames[2] = { img, blurred };
	uint64_t sigs[2] = { sig, sig + 1 };
	double ts[2] = { -amount, 1 - amount }; // the nearer, the heavier
	struct pl_frame_mix mix = { .num_frames = 2, .frames = frames, .signatures = sigs, .timestamps = ts, .vsync_duration = 0.5f };
	return pl_render_image_mix(main, &mix, target, &p);
}

static void cc_blur_free(pl_gpu gpu)
{
	for(int i = 0; i < CC_BLUR_STEPS; i++)
	{
		pl_renderer_destroy(&cc_blur_small[i]);
		pl_tex_destroy(gpu, &cc_blur_tex[i]);
	}
}
