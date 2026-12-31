class_name LookGrade
## The film grade, as a colour table applied after tone mapping. Measured against the artifact:
## deep but open blacks, warm middle, soft whites, a little less colour in the dark.

const SIZE := 33

static var _made: ImageTexture3D


static func table() -> ImageTexture3D:
	if _made == null:
		var slices: Array[Image] = []
		for b in SIZE:
			var im := Image.create(SIZE, SIZE, false, Image.FORMAT_RGB8)
			for g in SIZE:
				for r in SIZE:
					im.set_pixel(r, g, grade(Color(r, g, b) / (SIZE - 1.0)))
			slices.append(im)
		_made = ImageTexture3D.new()
		_made.create(Image.FORMAT_RGB8, SIZE, SIZE, SIZE, false, slices)
	return _made


static func grade(c: Color) -> Color:
	var y := c.r * 0.2126 + c.g * 0.7152 + c.b * 0.0722
	# Toe: pulls the grey out of the blacks and leaves the middle where it was.
	var want := y * smoothstep(-0.22, 0.42, y)
	want = lerpf(want, y, smoothstep(0.35, 0.6, y))
	var k := want / y if y > 0.0001 else 1.0
	var out := Vector3(c.r, c.g, c.b) * k
	var grey := Vector3.ONE * want
	out = grey + (out - grey) * lerpf(0.78, 1.0, smoothstep(0.02, 0.3, want))
	# Cool in the dark, warm in the middle.
	out += Vector3(-0.004, 0.0, 0.005) * (1.0 - smoothstep(0.0, 0.25, want)) * smoothstep(0.0, 0.05, want)
	out *= Vector3.ONE.lerp(Vector3(1.012, 1.0, 0.975), sin(PI * clampf(want, 0.0, 1.0)))
	return Color(clampf(out.x, 0, 1), clampf(out.y, 0, 1), clampf(out.z, 0, 1))
