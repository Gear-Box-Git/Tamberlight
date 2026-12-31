## How armour is stretched and placed on each of the game's people. Made by art/gear/measure.py; do not edit.
class_name BodyFit

## Joints of the person armour is built on, with the arms hanging. Right side.
const JOINTS := {
	"hips": Vector3(0.0000, 0.9630, 0.0243),
	"spine": Vector3(0.0000, 1.0518, 0.0568),
	"chest": Vector3(-0.0000, 1.1855, 0.0596),
	"head": Vector3(0.0000, 1.6313, -0.0141),
	"upper_arm": Vector3(0.1893, 1.4294, 0.0118),
	"forearm": Vector3(0.2560, 1.1797, 0.0072),
	"hand": Vector3(0.3072, 0.9259, -0.0286),
	"thigh": Vector3(0.1129, 0.9528, 0.0350),
	"shin": Vector3(0.1550, 0.5195, 0.0006),
	"foot": Vector3(0.1955, 0.0730, 0.0170),
}
## limbs: thickness, length. trunk: width, height, depth, then metres to move forward and up.
## neck and back: where collars and packs sit. hand: size, then the way it points and the way its back faces.
const PEOPLE := {
	"body_m": {
		"upper_arm": [1.0, 1.0],
		"forearm": [1.0, 1.0],
		"thigh": [1.0, 1.0],
		"shin": [1.0, 1.0],
		"hips": [1.0, 1.0, 1.0, 0.0, 0.0],
		"spine": [1.0, 1.0, 1.0, 0.0, 0.0],
		"chest": [1.0, 1.0, 1.0, 0.0, 0.0],
		"neck": [-0.0, 1.1855, 0.0316],
		"back": [0.0, 1.1855, 0.0316],
		"hand": [1.0, 0.433, -0.4693, -0.7696, 0.762, 0.6475, 0.0024],
		"foot": 1.0,
	},
	"body_f": {
		"upper_arm": [0.881, 0.948],
		"forearm": [0.894, 0.854],
		"thigh": [0.981, 0.917],
		"shin": [0.961, 0.88],
		"hips": [1.043, 0.976, 0.963, -0.0131, 0.0],
		"spine": [0.962, 0.976, 0.916, 0.0165, 0.0118],
		"chest": [0.87, 0.976, 0.872, -0.0102, -0.0187],
		"neck": [-0.0, 1.0666, 0.0352],
		"back": [0.0, 1.0859, -0.0168],
		"hand": [0.864, 0.4308, -0.5253, -0.7338, 0.7608, 0.6473, -0.0473],
		"foot": 0.89,
	},
	"body_m2": {
		"upper_arm": [1.07, 0.954],
		"forearm": [1.03, 0.988],
		"thigh": [1.076, 0.865],
		"shin": [1.073, 1.066],
		"hips": [1.121, 0.98, 1.217, 0.0073, 0.0],
		"spine": [1.133, 0.98, 1.261, -0.0068, -0.0004],
		"chest": [1.077, 0.98, 1.154, -0.0121, -0.004],
		"neck": [-0.0, 1.1583, 0.0312],
		"back": [0.0, 1.1575, 0.0605],
		"hand": [0.943, 0.4296, -0.4732, -0.7691, 0.7596, 0.6504, -0.0058],
		"foot": 1.003,
	},
	"body_f2": {
		"upper_arm": [0.789, 0.912],
		"forearm": [0.842, 0.816],
		"thigh": [0.914, 0.91],
		"shin": [0.913, 0.85],
		"hips": [0.971, 0.923, 0.889, -0.0152, 0.0],
		"spine": [0.902, 0.923, 0.871, 0.011, 0.008],
		"chest": [0.805, 0.923, 0.814, -0.0122, -0.0254],
		"neck": [-0.0, 1.0195, 0.026],
		"back": [0.0, 1.0454, -0.0173],
		"hand": [0.827, 0.4235, -0.5215, -0.7407, 0.7656, 0.6419, -0.0416],
		"foot": 0.87,
	},
}
