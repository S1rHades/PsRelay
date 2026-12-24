// PSRelay engine: the game, blurred, behind the Control Center (v2.35).
//
// The console's own text (menus, subtitles, a HUD) showed through the Control
// Center and mixed with its words. While the menu is open the picture is
// shrunk in two steps, the second with a wide Gaussian filter, and enlarged
// again. That takes the place of debanding, upscaling and sharpening, so a
// frame takes less drawing with the menu open than closed (software Vulkan,
// 1080p with FSR: 32 ms against 77 ms).
// Only libplacebo here, no Windows calls.
#pragma once
#include <math.h>
#include <libplacebo/renderer.h>

// Fewer rows, more blur. Relative to the picture, so it looks the same in a
// small window and on a 4K screen.
#define CC_BLUR_ROWS 54
// The first step, unfiltered: the wide filter then reads a small picture.
#define CC_BLUR_FIRST_ROWS 270

static pl_renderer cc_blur_small; // its own, so the main one keeps its scalers from frame to frame
static pl_tex cc_blur_tex[2];

// Draws img into target, blurred. base: the stream's own settings (colour,
// dithering, timing). False: draw the picture as usual.
static bool cc_blur_draw(pl_log log, pl_gpu gpu, pl_renderer main, const struct pl_frame *img,
		const struct pl_frame *target, const struct pl_render_params *base)
{
	static const int rows[2] = { CC_BLUR_FIRST_ROWS, CC_BLUR_ROWS };
	float aspect = fabsf(pl_rect_w(img->crop) / pl_rect_h(img->crop));
	pl_fmt fmt = pl_find_named_fmt(gpu, "rgba16f"); // 8 bits would band, and HDR needs more
	if(!cc_blur_small)
		cc_blur_small = pl_renderer_create(log, gpu);
	if(!fmt || !cc_blur_small)
		return false;
	struct pl_filter_config gauss = pl_filter_gaussian;
	gauss.blur = 1.6f; // wide enough that the enlarged picture shows no grid
	struct pl_render_params p = pl_render_fast_params;
	p.disable_linear_scaling = true; // blurred in linear light, white text glows
	p.info_callback = base->info_callback;
	struct pl_frame small[2];
	for(int i = 0; i < 2; i++)
	{
		if(!pl_tex_recreate(gpu, &cc_blur_tex[i], pl_tex_params(.w = (int)ceilf(rows[i] * aspect), .h = rows[i],
				.format = fmt, .renderable = true, .sampleable = true, .blit_dst = true)))
			return false;
		small[i] = (struct pl_frame) {
			.num_planes = 1,
			.planes = {{ .texture = cc_blur_tex[i], .components = 4, .component_mapping = {0, 1, 2, 3} }},
			.repr = pl_color_repr_rgb,
			.color = img->color, // converted (and tone mapped) once, in the last draw
			.crop = { 0, 0, (float)cc_blur_tex[i]->params.w, (float)rows[i] },
		};
		p.downscaler = i ? &gauss : NULL;
		if(!pl_render_image(cc_blur_small, i ? &small[0] : img, &small[i], &p))
			return false;
	}
	p = *base;
	p.upscaler = &gauss;
	p.disable_linear_scaling = true;
	p.sigmoid_params = NULL;
	p.deband_params = NULL;
	p.hooks = NULL;
	p.num_hooks = 0;
	return pl_render_image(main, &small[1], target, &p);
}

static void cc_blur_free(pl_gpu gpu)
{
	pl_renderer_destroy(&cc_blur_small);
	pl_tex_destroy(gpu, &cc_blur_tex[0]);
	pl_tex_destroy(gpu, &cc_blur_tex[1]);
}
