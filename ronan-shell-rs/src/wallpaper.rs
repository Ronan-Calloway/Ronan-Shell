use fast_image_resize::images::Image;
use fast_image_resize::{FilterType, PixelType, ResizeAlg, ResizeOptions, Resizer};
use image::GenericImageView;
use std::path::Path;

/// Decode source wallpaper (even 8K 7680x4800), aspect-fill crop & Lanczos3 downscale
/// directly to exact output physical pixels (w x h) in Wayland Xrgb8888 ([B, G, R, 255]).
/// Drops the decoded full-resolution buffer immediately and trims heap.
pub fn render_native_wallpaper_xrgb8888(path: &Path, target_w: u32, target_h: u32) -> Result<Vec<u8>, String> {
    let img = image::open(path).map_err(|e| format!("open {}: {}", path.display(), e))?;
    let (src_w, src_h) = img.dimensions();

    // Aspect-fill source crop rectangle
    let src_ratio = src_w as f64 / src_h.max(1) as f64;
    let dst_ratio = target_w as f64 / target_h.max(1) as f64;

    let (crop_x, crop_y, crop_w, crop_h) = if (src_ratio - dst_ratio).abs() < 0.001 {
        (0, 0, src_w, src_h)
    } else if src_ratio > dst_ratio {
        let cw = ((src_h as f64) * dst_ratio).round() as u32;
        ((src_w.saturating_sub(cw)) / 2, 0, cw.max(1), src_h)
    } else {
        let ch = ((src_w as f64) / dst_ratio).round() as u32;
        (0, (src_h.saturating_sub(ch)) / 2, src_w, ch.max(1))
    };

    let cropped = if crop_w == src_w && crop_h == src_h {
        img.to_rgba8()
    } else {
        img.crop_imm(crop_x, crop_y, crop_w, crop_h).to_rgba8()
    };
    drop(img);

    let cw = cropped.width();
    let ch = cropped.height();
    let src_buf = cropped.into_raw();
    let src_img = Image::from_vec_u8(cw, ch, src_buf, PixelType::U8x4)
        .map_err(|e| format!("src image wrap: {}", e))?;

    let mut dst_img = Image::new(target_w, target_h, PixelType::U8x4);
    let mut resizer = Resizer::new();
    let opts = ResizeOptions::new().resize_alg(ResizeAlg::Convolution(FilterType::Lanczos3));
    resizer
        .resize(&src_img, &mut dst_img, Some(&opts))
        .map_err(|e| format!("resize: {}", e))?;
    drop(src_img);

    let mut out = dst_img.into_vec();
    // Swizzle RGBA -> BGRA (XRGB8888 little-endian) in-place
    for px in out.chunks_exact_mut(4) {
        px.swap(0, 2);
        px[3] = 255;
    }

    unsafe {
        libc::malloc_trim(0);
    }
    Ok(out)
}
