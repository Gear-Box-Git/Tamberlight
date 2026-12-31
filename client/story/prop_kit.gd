extends RefCounted
## Builds one mesh out of bevelled boxes, turned shapes and tubes, with one surface for each look.
## Vertex colours are what gear.gdshader wants: red is edge wear, green is shade, blue is random by piece.

const EDGE := 0.72
const FACE := 0.36

## Where the next pieces go. Set it back to IDENTITY when done.
var at := Transform3D.IDENTITY
var _parts := {}
var _look := ""
var _rng := RandomNumberGenerator.new()
var _v: PackedVector3Array
var _n: PackedVector3Array
var _c: PackedColorArray
var _i: PackedInt32Array


func _init(number := 1) -> void:
	_rng.seed = number


## A box with cut corners. `turn` is in degrees.
func box(look: String, centre: Vector3, size: Vector3, bevel := 0.006, turn := Vector3.ZERO) -> void:
	_open(look)
	var piece := at * Transform3D(_basis(turn), centre)
	var h := size * 0.5
	var cut := minf(bevel, size[size.min_axis_index()] * 0.4)
	var tint := _rng.randf()
	for rim in (2 if cut > 0.0 else 1):
		var first := _v.size()
		for axis in 3:
			for k in 8:
				var way := Vector3(1 if k & 1 else -1, 1 if k & 2 else -1, 1 if k & 4 else -1)
				var inset := Vector3.ONE * cut
				inset[axis] = 0.0
				var out := Vector3.ZERO
				out[axis] = way[axis]
				_point(piece, way * (h - inset), out, EDGE if rim else FACE, tint)
		for axis in 3:
			var b := 1 << ((axis + 1) % 3)
			var c := 1 << ((axis + 2) % 3)
			for k in 4:
				if rim:  # the four edges that run along this axis
					var on := (b if k & 1 else 0) | (c if k & 2 else 0)
					var p := first + (axis + 1) % 3 * 8 + on
					var q := first + (axis + 2) % 3 * 8 + on
					_quad(p, p + (1 << axis), q + (1 << axis), q)
				elif k < 2:
					var f := first + axis * 8 + ((1 << axis) if k else 0)
					_quad(f, f + b, f + b + c, f + c)
		if rim:
			for k in 8:
				_tri(first + k, first + 8 + k, first + 16 + k)
	_close()


## A shape turned round +Y from points of (radius, height), bottom to top. Short steps count as edges.
func lathe(look: String, points: PackedVector2Array, around := 16, centre := Vector3.ZERO, turn := Vector3.ZERO, inside := false) -> void:
	_open(look)
	var piece := at * Transform3D(_basis(turn), centre)
	var tint := _rng.randf()
	var outs := PackedVector2Array()
	for s in points.size() - 1:
		var d := points[s + 1] - points[s]
		outs.append((Vector2(-d.y, d.x) if inside else Vector2(d.y, -d.x)).normalized())
	for s in outs.size():
		var step := points[s].distance_to(points[s + 1])
		var worn := EDGE if step < 0.013 else FACE
		var first := _v.size()
		for e in 2:
			var out := outs[s]
			var next := s + (1 if e else -1)
			if next >= 0 and next < outs.size() and out.dot(outs[next]) > 0.6:
				out = (out + outs[next]).normalized()
			for k in around + 1:
				var a := TAU * k / around
				var p := points[s + e]
				_point(piece, Vector3(cos(a) * p.x, p.y, sin(a) * p.x), Vector3(cos(a) * out.x, out.y, sin(a) * out.x), worn, tint)
		for k in around:
			_quad(first + k, first + k + 1, first + around + k + 2, first + around + k + 1)
	_close()


## A round bar with softened ends, from one point to another.
func rod(look: String, from: Vector3, to: Vector3, radius: float, around := 8, cut := 0.004) -> void:
	var long := from.distance_to(to)
	cut = minf(cut, radius * 0.5)
	var was := at
	at = at * Transform3D(Basis(Quaternion(Vector3.UP, (to - from) / long)) if (to - from).normalized().y > -0.999 else Basis(Vector3.RIGHT, PI), from)
	lathe(look, [Vector2(0, 0), Vector2(radius - cut, 0), Vector2(radius, cut), Vector2(radius, long - cut), Vector2(radius - cut, long), Vector2(0, long)], around)
	at = was


## A bent pipe, cable or wire through the points. `closed` joins the ends.
func tube(look: String, points: PackedVector3Array, radius: float, around := 6, closed := false) -> void:
	_open(look)
	var tint := _rng.randf()
	var n := points.size()
	var first := _v.size()
	var side := Vector3.ZERO
	var rings := n + 1 if closed else n
	for r in rings:
		var i := r % n
		var before := points[(i - 1 + n) % n] if closed or i > 0 else points[i]
		var after := points[(i + 1) % n] if closed or i < n - 1 else points[i]
		var along := (after - before).normalized()
		if side == Vector3.ZERO:
			side = along.cross(Vector3.UP if absf(along.y) < 0.9 else Vector3.RIGHT).normalized()
		side = (side - along * side.dot(along)).normalized()
		var up := along.cross(side)
		for k in around + 1:
			var a := TAU * k / around
			var out := side * cos(a) + up * sin(a)
			_point(at, points[i] + out * radius, out, FACE, tint)
	for r in rings - 1:
		for k in around:
			var p := first + r * (around + 1) + k
			_quad(p, p + 1, p + around + 2, p + around + 1)
	_close()


## A flat ring of round bar, lying across +Y.
func hoop(look: String, centre: Vector3, radius: float, thick: float, steps := 20, turn := Vector3.ZERO, around := 6) -> void:
	var was := at
	at = at * Transform3D(_basis(turn), centre)
	var points := PackedVector3Array()
	for k in steps:
		points.append(Vector3(cos(TAU * k / steps), 0, sin(TAU * k / steps)) * radius)
	tube(look, points, thick, around, true)
	at = was


## One flat piece, seen from +Y only. `lift` bends its corners up: a sheet of paper or a label.
func sheet(look: String, centre: Vector3, size: Vector2, turn := Vector3.ZERO, lift := 0.0) -> void:
	_open(look)
	var piece := at * Transform3D(_basis(turn), centre)
	var tint := _rng.randf()
	var cells := 4 if lift > 0.0 else 1
	var first := _v.size()
	for j in cells + 1:
		for i in cells + 1:
			var p := Vector2(float(i) / cells - 0.5, float(j) / cells - 0.5)
			var rise := lift * (p.x + p.y) * absf(p.x + p.y)
			var slope := lift * 2.0 * absf(p.x + p.y)
			_point(piece, Vector3(p.x * size.x, maxf(rise, 0.0), p.y * size.y), Vector3(-slope / size.x if rise > 0.0 else 0.0, 1, -slope / size.y if rise > 0.0 else 0.0), 0.0, tint)
	for j in cells:
		for i in cells:
			var p := first + j * (cells + 1) + i
			_quad(p, p + 1, p + cells + 2, p + cells + 1)
	_close()


## The top of a stuffed pillow, lying on something flat.
func cushion(look: String, centre: Vector3, size: Vector3) -> void:
	_open(look)
	var piece := at * Transform3D(Basis.IDENTITY, centre)
	var tint := _rng.randf()
	const CELLS := 8
	var first := _v.size()
	for j in CELLS + 1:
		for i in CELLS + 1:
			# Closer together at the rim, where it is steep. The sides draw in a little between the corners.
			var p := Vector2(sin((float(i) / CELLS - 0.5) * PI), sin((float(j) / CELLS - 0.5) * PI))
			var high := sqrt(maxf((1.0 - p.x * p.x) * (1.0 - p.y * p.y), 0.0))
			var flat := Vector2(p.x * (0.94 + 0.06 * p.y * p.y), p.y * (0.92 + 0.08 * p.x * p.x)) * 0.5
			var out := Vector3(p.x * absf(p.x), 0.25 + high, p.y * absf(p.y))
			_point(piece, Vector3(flat.x * size.x, high * size.y, flat.y * size.z), out, FACE, tint)
	for j in CELLS:
		for i in CELLS:
			var a := first + j * (CELLS + 1) + i
			_quad(a, a + 1, a + CELLS + 2, a + CELLS + 1)
	_close()


## Every surface, with `material_for` called with the name of each look.
func mesh(material_for: Callable) -> ArrayMesh:
	var made := ArrayMesh.new()
	for look: String in _parts:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = _parts[look][0]
		arrays[Mesh.ARRAY_NORMAL] = _parts[look][1]
		arrays[Mesh.ARRAY_COLOR] = _parts[look][2]
		arrays[Mesh.ARRAY_INDEX] = _parts[look][3]
		made.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		made.surface_set_material(made.get_surface_count() - 1, material_for.call(look))
	return made


## Points on a smooth line through `points`, for cables.
static func smooth(points: PackedVector3Array, steps := 5) -> PackedVector3Array:
	var curve := PackedVector3Array()
	var last := points.size() - 1
	for i in last:
		for s in steps:
			curve.append(points[i].cubic_interpolate(points[i + 1], points[maxi(i - 1, 0)], points[mini(i + 2, last)], float(s) / steps))
	curve.append(points[last])
	return curve


static func _basis(turn: Vector3) -> Basis:
	return Basis.from_euler(turn * PI / 180.0)


# The arrays are taken out of the dictionary while a piece is added, so that they are not copied.
func _open(look: String) -> void:
	_look = look
	var part: Array = _parts.get(look, [PackedVector3Array(), PackedVector3Array(), PackedColorArray(), PackedInt32Array()])
	_parts[look] = []
	_v = part[0]
	_n = part[1]
	_c = part[2]
	_i = part[3]


func _close() -> void:
	_parts[_look] = [_v, _n, _c, _i]


func _point(piece: Transform3D, p: Vector3, out: Vector3, worn: float, tint: float) -> void:
	p = piece * p
	out = (piece.basis * out).normalized()
	_v.append(p)
	_n.append(out)
	# Darker underneath and close to the floor.
	_c.append(Color(worn, lerpf(1.0, 0.62, clampf(-out.y, 0.0, 1.0)) * lerpf(0.78, 1.0, smoothstep(0.0, 0.2, p.y)), tint))


func _quad(a: int, b: int, c: int, d: int) -> void:
	_tri(a, b, c)
	_tri(a, c, d)


# Turns the triangle to face the way its corners do, and drops it if it has no area.
func _tri(a: int, b: int, c: int) -> void:
	var out := (_v[b] - _v[a]).cross(_v[c] - _v[a])
	if out.length_squared() < 1e-14:
		return
	if out.dot(_n[a] + _n[b] + _n[c]) > 0.0:
		_i.append_array([a, c, b])
	else:
		_i.append_array([a, b, c])
