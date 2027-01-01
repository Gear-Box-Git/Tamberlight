# Armour models

One `.glb` per piece: `client/assets/gear/armour/<maker>_<weight>_<slot>.glb`, six slots (helmet, chest, arms, legs, boots, pack), three weights.
Built by `armour_<maker>.py [slot...]` on top of `worn.py`. `armour_dray.py` is the worked example.

Rules that let any piece go with any other:

- Lay plates on the shared skins in `worn.py` (`TORSO_SKIN`, `limb()`, `shoulder()`), never at hand-typed places, which are measured from the game's own person in a pressure suit by `measure.py`. Run it again, then rebuild, if the people or their suit change.
- Everything is on the node of the bone it rides on: `head chest spine hips`, `hose` (Harrow's air hoses, which ride on the chest) and, for each side, `shoulder upper_arm forearm hand thigh shin foot`. Nothing crosses a joint unless it is on the bone above and stands clear of the one below.
- Shoulder caps go on `shoulder`, which turns only half as far forward as the arm (`shoulder_cap.gd`), so a cap stays on top when aiming. Plates lower on the arm go on `upper_arm`.
- Straps over the shoulder use `harness()`, which lies on the measured suit and passes outside its neck ring. Belts and straps right round a limb use `band()`, which rides over pockets and the fullest of the four bodies.
- A helmet's collar stands on the suit's neck ring through `seat()`. Hide the shared suit's `plates`, `pack`, `helmet`, `visor` and `boots` when armour is worn, and keep `suit_pressure`, `gloves` and `ring_neck`.
- Space each slot may use, above the pressure suit:
  - **helmet**: above z 1.488, within 0.19 m of the middle line sideways and 0.20 m front to back. The collar goes on `chest`, the rest on `head`.
  - **chest**: torso from z 0.93 to 1.46 (shoulder straps up to 1.486). At the back, between 140 and 220 degrees, no more than 16 mm thick. Nothing beyond x 0.215 above z 1.20, to leave room for arms.
  - **arms**: upper arm and forearm down to t 0.86. Shoulder pieces stay outside x 0.135.
  - **legs**: thigh from t 0.18, shin from t -0.12 to 0.74.
  - **boots**: shin from t 0.78, foot, forearm from t 0.88, hand.
  - **pack**: behind y -0.136 (export moves it back another 12 mm to clear every back plate), z 0.88 to 1.62, within 0.26 m sideways. Hoses or straps may come forward over the shoulder between x 0.125 and 0.165 or outside the helmet space.
- A piece is under 24,000 triangles. Keep text small and rare.
- A wearer can have a number from 0 to 999 on the chest, shoulders and pack. `digits.py` draws the figures, and `PACK_NUMBERS` and `CHEST_NUMBERS` in `client/gear/gear_look.gd` say where they go on each set. A new set needs a line in both.
- `test_armour.py` runs the first half of `check_armour.py` with every landing that touches `art/`.
- `check_armour.py` looks for pieces of different slots passing through each other, for every pair of makers, more than 5 mm deep. The powered suit is only worn whole, so it is left out. It also checks that a set's outline gives away its maker. It looks at the standing pose only.
- `check_worn.py` puts every set on all four bodies in seven poses and lists cloth above plates and plates of one set inside each other. Joints that overlap by design are listed too, so read it as a list of places to look at, not as pass or fail.

`suit_look.gd` gives the shared pressure suit and skin suit each maker's own cloth.

Known faults: with the arms hanging straight down, 2 of 225 chest and arm pairs, both of different makers, touch by up to 5 mm. Deep squats and raised arms let cloth fold over the edge of some plates.

In the game:
- **Neck:** `ArmourModel.wear` adds a cloth hood (`NeckSeal`) with every helmet, cut from the wearer's own neck, so no skin shows when they look down.
- **First person:** give a helmet's nodes `PersonRig.OWN_HEAD_LAYER` with `ArmourModel.set_layer`, or the wearer sees the inside of it.
- **Sitting:** `PackStow` hangs the pack on the rear of the seat. `seat_room.py` measures the room behind every ship seat into `client/gear/seat_room.json`; run it again when a cabin changes. `client/gear/dev/seated.gd` takes pictures of someone sitting down.
- **Hoses:** `HoseSwing` swings the `hose` node between its fixed ends, `hose_in` and `hose_out`, and moves it out of the way of a raised or aiming arm. `ArmourModel.wear` adds it.

Shoulder plates of one maker meet helmets and collars of every other, so `client/gear/shoulder_cap.gd` rocks and slides a plate away from the helmet or collar beside it (`head_room.gd` measures how wide those are). A plate that should move like that belongs in the part named `shoulder`, and nothing that sits low on the arm does. Under an earned jacket the game leaves out the suit that `jacket_fit.gd` says is covered; `jacket.py` writes that file.
