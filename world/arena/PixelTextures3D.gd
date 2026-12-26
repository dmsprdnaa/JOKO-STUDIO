class_name PixelTextures3D
## Procedural crisp pixel-art ImageTexture generators (NEAREST) for HD-2D environments.


static func trail_z_at(world_x: float) -> float:
	return sin(world_x * 0.19) * 1.45


static func make_ground_map_texture(size_px: int = 512, arena_size: float = 30.0) -> ImageTexture:
	var img := Image.create(size_px, size_px, false, Image.FORMAT_RGBA8)
	var rng := RandomNumberGenerator.new()
	rng.seed = 2026

	var g_deep := Color(0.16, 0.27, 0.15, 1.0)
	var g_dark := Color(0.21, 0.34, 0.19, 1.0)
	var g_mid := Color(0.27, 0.42, 0.23, 1.0)
	var g_light := Color(0.35, 0.51, 0.28, 1.0)

	var d_dark := Color(0.36, 0.25, 0.19, 1.0)
	var d_mid := Color(0.47, 0.34, 0.26, 1.0)
	var d_light := Color(0.57, 0.43, 0.33, 1.0)
	var d_pebble := Color(0.31, 0.23, 0.19, 1.0)

	for py in range(size_px):
		var wz := (float(py) / float(size_px) - 0.5) * arena_size
		for px in range(size_px):
			var wx := (float(px) / float(size_px) - 0.5) * arena_size
			var trail_z := trail_z_at(wx)
			var edge_wobble := sin(wx * 1.15 + wz * 0.7) * 0.25 + cos(wx * 2.3 - wz * 1.6) * 0.16
			var dist_trail := absf(wz - trail_z) + edge_wobble

			if dist_trail < 1.35:
				var r := rng.randf()
				var col := d_mid
				if r < 0.18:
					col = d_dark
				elif r < 0.34:
					col = d_light
				elif r > 0.965:
					col = d_pebble
				img.set_pixel(px, py, col)
			elif dist_trail < 1.75:
				var r := rng.randf()
				img.set_pixel(px, py, d_dark if r < 0.52 else g_deep)
			else:
				var patch := sin(wx * 0.55) * cos(wz * 0.55) + sin((wx + wz) * 0.9) * 0.45
				var r := rng.randf()
				var col := g_dark
				if patch > 0.38:
					col = g_light if r < 0.35 else g_mid
				elif patch < -0.30:
					col = g_deep if r < 0.45 else g_dark
				elif r < 0.22:
					col = g_deep
				elif r > 0.86:
					col = g_mid
				img.set_pixel(px, py, col)

	# Crisp 2px organic moss/pebble clusters scaled for 512x512 pixel density
	for i in range(2200):
		var rx := rng.randi_range(1, size_px - 3)
		var ry := rng.randi_range(1, size_px - 3)
		var wz := (float(ry) / float(size_px) - 0.5) * arena_size
		var wx := (float(rx) / float(size_px) - 0.5) * arena_size
		if absf(wz - trail_z_at(wx)) < 1.2:
			img.set_pixel(rx, ry, d_light)
			img.set_pixel(rx + 1, ry + 1, d_pebble)
		else:
			var tuft_col := g_light if rng.randf() < 0.55 else g_deep
			img.set_pixel(rx, ry, tuft_col)
			img.set_pixel(rx + 1, ry, tuft_col)

	return ImageTexture.create_from_image(img)


static func make_seamless_forest_tile_64() -> ImageTexture:
	var s := 64
	var img := Image.create(s, s, false, Image.FORMAT_RGBA8)
	var rng := RandomNumberGenerator.new()
	rng.seed = 909
	var g_deep := Color(0.16, 0.27, 0.15, 1.0)
	var g_dark := Color(0.21, 0.34, 0.19, 1.0)
	var g_mid := Color(0.27, 0.42, 0.23, 1.0)
	var g_light := Color(0.34, 0.49, 0.27, 1.0)

	for y in range(s):
		for x in range(s):
			var r := rng.randf()
			var col := g_dark
			if r < 0.24:
				col = g_deep
			elif r > 0.80:
				col = g_mid
			img.set_pixel(x, y, col)

	for i in range(95):
		var tx := rng.randi_range(0, s - 1)
		var ty := rng.randi_range(0, s - 1)
		var col := g_light if rng.randf() < 0.5 else g_deep
		img.set_pixel(tx, ty, col)
		img.set_pixel((tx + 1) % s, ty, col)
	return ImageTexture.create_from_image(img)


static func make_mossy_stone_texture() -> ImageTexture:
	var s := 32
	var img := Image.create(s, s, false, Image.FORMAT_RGBA8)
	var rng := RandomNumberGenerator.new()
	rng.seed = 4041
	var s_deep := Color(0.22, 0.25, 0.28, 1.0)
	var s_dark := Color(0.30, 0.33, 0.36, 1.0)
	var s_mid := Color(0.41, 0.44, 0.47, 1.0)
	var s_light := Color(0.52, 0.55, 0.57, 1.0)
	var moss_dark := Color(0.18, 0.31, 0.16, 1.0)
	var moss_mid := Color(0.24, 0.40, 0.20, 1.0)

	# Base organic speckled stone without periodic grid checkerboards
	for y in range(s):
		for x in range(s):
			var r := rng.randf()
			var col := s_mid
			if r < 0.22:
				col = s_dark
			elif r > 0.82:
				col = s_light
			img.set_pixel(x, y, col)

	# Irregular multi-pixel rocky blotches
	for _i in range(28):
		var bx := rng.randi_range(0, s - 1)
		var by := rng.randi_range(0, s - 1)
		var bw := rng.randi_range(2, 5)
		var bh := rng.randi_range(2, 4)
		var bcol := s_dark if rng.randf() < 0.55 else s_light
		for dy in range(bh):
			for dx in range(bw):
				var px := (bx + dx) % s
				var py := (by + dy) % s
				if rng.randf() < 0.78:
					img.set_pixel(px, py, bcol)

	# Subtle organic fracture crevices
	var cx := 4
	var cy := rng.randi_range(9, 15)
	for _step in range(18):
		img.set_pixel(cx % s, cy % s, s_deep)
		cx += 1
		if rng.randf() < 0.35:
			cy = clampi(cy + (1 if rng.randf() < 0.5 else -1), 2, s - 3)

	# Natural dark moss clusters tucked in lower corners/crevices
	for _m in range(14):
		var mx := rng.randi_range(0, s - 1)
		var my := rng.randi_range(16, s - 1)
		for dy in range(rng.randi_range(2, 4)):
			for dx in range(rng.randi_range(2, 5)):
				var px := (mx + dx) % s
				var py := clampi(my + dy, 0, s - 1)
				if rng.randf() < 0.72:
					img.set_pixel(px, py, moss_dark if rng.randf() < 0.6 else moss_mid)

	return ImageTexture.create_from_image(img)


static func make_wood_crate_texture() -> ImageTexture:
	var s := 32
	var img := Image.create(s, s, false, Image.FORMAT_RGBA8)
	var w_out := Color(0.20, 0.13, 0.09, 1.0)
	var w_dark := Color(0.34, 0.22, 0.15, 1.0)
	var w_mid := Color(0.48, 0.33, 0.22, 1.0)
	var w_light := Color(0.60, 0.43, 0.29, 1.0)
	var iron := Color(0.25, 0.28, 0.31, 1.0)

	for y in range(s):
		for x in range(s):
			var border := x < 2 or x >= s - 2 or y < 2 or y >= s - 2
			var frame := x < 4 or x >= s - 4 or y < 4 or y >= s - 4
			var diag := absi(x - y) <= 1 or absi((s - 1 - x) - y) <= 1
			if border:
				img.set_pixel(x, y, w_out)
			elif frame or diag:
				img.set_pixel(x, y, w_light if (x + y) % 5 != 0 else w_mid)
			elif y % 6 == 0:
				img.set_pixel(x, y, w_dark)
			else:
				img.set_pixel(x, y, w_mid if (x + y) % 7 != 0 else w_dark)
	for cx in [3, s - 4]:
		for cy in [3, s - 4]:
			img.set_pixel(cx, cy, iron)
	return ImageTexture.create_from_image(img)


static func make_old_brick_texture() -> ImageTexture:
	var s := 32
	var img := Image.create(s, s, false, Image.FORMAT_RGBA8)
	var rng := RandomNumberGenerator.new()
	rng.seed = 404
	var mortar := Color(0.22, 0.23, 0.21, 1.0)
	var b1 := Color(0.44, 0.36, 0.33, 1.0)
	var b2 := Color(0.52, 0.42, 0.37, 1.0)
	var b3 := Color(0.36, 0.31, 0.29, 1.0)
	var moss := Color(0.24, 0.40, 0.22, 1.0)

	for y in range(s):
		var row := y / 8
		var row_seam := (y % 8 == 0)
		for x in range(s):
			var col_seam := ((x + row * 8) % 16 == 0)
			if row_seam or col_seam:
				img.set_pixel(x, y, mortar)
			else:
				var brick_id := ((x + row * 8) / 16) + row * 3
				var col := b1 if brick_id % 3 == 0 else (b2 if brick_id % 3 == 1 else b3)
				if rng.randf() < 0.14:
					col = b3
				if y > 23 and rng.randf() < 0.28:
					col = moss
				img.set_pixel(x, y, col)
	return ImageTexture.create_from_image(img)


static func make_bark_texture() -> ImageTexture:
	var s := 32
	var img := Image.create(s, s, false, Image.FORMAT_RGBA8)
	var rng := RandomNumberGenerator.new()
	rng.seed = 505
	var t_dark := Color(0.22, 0.15, 0.11, 1.0)
	var t_mid := Color(0.34, 0.24, 0.17, 1.0)
	var t_light := Color(0.44, 0.31, 0.22, 1.0)
	var moss := Color(0.24, 0.38, 0.20, 1.0)

	for y in range(s):
		for x in range(s):
			var strip := (x + int(sin(float(y) * 0.35))) % 5
			var col := t_mid
			if strip == 0:
				col = t_dark
			elif strip == 2 and rng.randf() < 0.65:
				col = t_light
			if y > 24 and rng.randf() < 0.32:
				col = moss
			img.set_pixel(x, y, col)
	return ImageTexture.create_from_image(img)


static func make_leaf_card_texture() -> ImageTexture:
	var s := 32
	var img := Image.create(s, s, false, Image.FORMAT_RGBA8)
	var rng := RandomNumberGenerator.new()
	rng.seed = 606
	var c_deep := Color(0.13, 0.27, 0.15, 1.0)
	var c_dark := Color(0.19, 0.37, 0.20, 1.0)
	var c_mid := Color(0.29, 0.50, 0.25, 1.0)
	var c_hi := Color(0.43, 0.64, 0.32, 1.0)

	var blobs: Array[Vector3] = [
		Vector3(16, 16, 8.2),
		Vector3(10, 15, 5.5),
		Vector3(22, 15, 5.5),
		Vector3(16, 10, 5.5),
		Vector3(15, 21, 5.2),
		Vector3(12, 11, 4.4),
		Vector3(20, 11, 4.4),
	]
	# Guarantee 2px transparent border padding so UV edges never wrap or bleed
	for y in range(2, s - 2):
		for x in range(2, s - 2):
			var best_l: float = -99.0
			var inside := false
			for b: Vector3 in blobs:
				var dx: float = float(x) - b.x
				var dy: float = float(y) - b.y
				var ang: float = atan2(dy, dx)
				var rad: float = b.z * (0.88 + 0.15 * sin(ang * 5.0 + b.x))
				if dx * dx + dy * dy <= rad * rad:
					inside = true
					var l: float = (-dx / b.z) * 0.45 + (-dy / b.z) * 0.8
					if l > best_l:
						best_l = l
			if inside:
				if rng.randf() < 0.18:
					best_l += 0.28 if rng.randf() < 0.5 else -0.28
				var col := c_deep
				if best_l > 0.52:
					col = c_hi
				elif best_l > 0.12:
					col = c_mid
				elif best_l > -0.32:
					col = c_dark
				img.set_pixel(x, y, col)
	return ImageTexture.create_from_image(img)


static func make_tall_grass_texture() -> ImageTexture:
	var w := 24
	var h := 24
	var img := Image.create(w, h, false, Image.FORMAT_RGBA8)
	var rng := RandomNumberGenerator.new()
	rng.seed = 707
	var r_root := Color(0.14, 0.26, 0.14, 1.0)
	var r_dark := Color(0.22, 0.38, 0.19, 1.0)
	var r_mid := Color(0.34, 0.54, 0.25, 1.0)
	var r_tip := Color(0.50, 0.69, 0.34, 1.0)

	var blades := [
		[4, 14, -2.5], [7, 18, -1.8], [9, 20, -0.8], [12, 21, 0.4],
		[15, 19, 1.2], [17, 17, 2.0], [20, 13, 2.6], [10, 15, -1.2], [14, 15, 1.4]
	]
	for b in blades:
		var bx := float(b[0])
		var bh := int(b[1])
		var bend := float(b[2])
		for i in range(bh):
			var t := float(i) / maxf(float(bh - 1), 1.0)
			var px := int(round(bx + bend * (t * t)))
			var py := h - 1 - i
			if px < 0 or px >= w or py < 0 or py >= h:
				continue
			var col := r_root if t < 0.22 else (r_dark if t < 0.50 else (r_mid if t < 0.82 else r_tip))
			img.set_pixel(px, py, col)
			if t < 0.45 and px + 1 < w and rng.randf() < 0.75:
				img.set_pixel(px + 1, py, r_dark if t > 0.2 else r_root)
	return ImageTexture.create_from_image(img)
