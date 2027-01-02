# Armour models

One `.glb` per piece: `client/assets/gear/armour/<maker>_<weight>_<slot>.glb`, six slots (helmet, chest, arms, legs, boots, pack), three weights.
Built by `armour_<maker>.py [slot...]` on top of `worn.py`. `armour_dray.py` is the worked example.

Rules that let any piece go with any other:

- Lay plates on the shared skins in `worn.py` (`TORSO_SKIN`, `limb()`, `shoulder()`), never at hand-typed places, which are measured from the game's own person in a pressure suit by `measure.py`. Run it again, then rebuild, if the people or their suit change.
- Everything is on the node of the bone it rides on: `head chest spine hips`, `hose` (Harrow's air hoses, which ride on the chest) and, for each side, `shoulder upper_arm forearm hand thigh shin foot`. Nothing crosses a joint unless it is on the bone above and stands clear of the one below.
- Shoulder caps go on `shoulder`, which turns only about a third as far forward as the arm (`shoulder_cap.gd`), so a cap stays on top when aiming. Plates lower on the arm go on `upper_arm`.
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
- `check_armour.py` looks for pieces of different slots passing through each other, for every pair of makers, more than 5 mm deep, standing as they were made. The powered suit is only worn whole, so it is left out. It also checks that a set's outline gives away its maker (that half needs `stand_in.py` to have been run).
- `check_posed.py` does the same on all four bodies in the 13 poses people are seen in, with each part put where the game puts it (`client/gear/dev/posed.gd` runs PersonRig, ShoulderCap, KneeCap, ThighPlate, PackRide and HoseSwing), and counts a fault only where it can be seen. The whole of it takes about ten minutes; `--short` takes half a minute and runs from `posed_short.json.gz`. `test_armour.py` runs both short checks with every landing that touches `art/`. Both fail on a mix that is new to `posed_known.json` or deeper in it. After a change to the poses or to the code that hangs armour, run `--keep`; after mending or accepting faults, `--accept` and `--short --accept`.
- `client/gear/dev/mixes.gd` takes contact sheets of any mix, pose and body, and of the two suits alone.
- `check_worn.py` puts every set on all four bodies in seven poses and lists cloth above plates and plates of one set inside each other. Joints that overlap by design are listed too, so read it as a list of places to look at, not as pass or fail.

`suit_look.gd` gives the shared pressure suit and skin suit each maker's own cloth.

Known faults (2 January 2027). Standing as the models were made, `check_armour.py` finds none. As people move, 229 mixes of two pieces still show one piece more than 5 mm inside another on some body in some pose, 42 of them more than 10 mm and 11 more than 20 mm (it was 467, 150 and 45). The list with depths is `posed_known.json`. Legs and packs never meet.
- **Powered suit against itself (worst, to 57 mm):** when aiming, its forearms meet its chest, its upper arms its collar, and its pack its hips. Its pack does not lean.
- **A hand on a heavy thigh plate (to 45 mm),** when seated: one mix, Ostrell heavy legs with Harrow light gloves.
- **Helmets and shoulder plates (to 33 mm),** when aiming down: Harrow heavy helmets with Dray arms (new with the plates that ride on a raised arm), and Harrow medium with Reefwright arms.
- **Harrow hoses (to 15 mm):** they still touch wide helmets and some chest plates.
- **Bent hips (to 14 mm):** thigh plates touch belts and belly plates when crouched or seated. This is most of the list.
- Cloth folds over the edge of plates in deep squats and with raised arms: `check_posed.py --cloth` lists 321 places, 88 of them shoulder plates. Lifted thigh plates and belts at the hips have the most.
- The shared pressure suit and skin suit themselves pucker or show a little skin at the shoulder with an arm overhead. Those meshes belong to the characters.

In the game:
- **Neck:** `ArmourModel.wear` adds a cloth hood (`NeckSeal`) with every helmet, cut from the wearer's own neck, so no skin shows when they look down.
- **First person:** give a helmet's nodes `PersonRig.OWN_HEAD_LAYER` with `ArmourModel.set_layer`, or the wearer sees the inside of it.
- **Sitting:** `PackStow` hangs the pack on the rear of the seat. `seat_room.py` measures the room behind every ship seat into `client/gear/seat_room.json`; run it again when a cabin changes. `client/gear/dev/seated.gd` takes pictures of someone sitting down.
- **Packs:** `PackRide` leans a pack about its shoulder straps, as far as the belt under it pushes; guns slung over it lean too. `ArmourModel.wear` tells it of the belts.
- **Thighs:** `ThighPlate` slides a thigh plate towards the knee on a bent hip and lifts its upper end. A hand that rests on it holds it still.
- **Knees:** `knee_pad()` in `worn.py` fills a knee cup with padding, so that a bent knee does not show its hollow side.
- **Shoulders:** `ShoulderCap` lets a plate ride up and back on a raised arm, unless a helmet or collar is there.
- **Chest loops:** `ChestLoad` hangs pouches made by `pouches.py`, and plain blocks from 14 m.
- `client/gear/dev/close.gd` takes one bone from six sides in several poses.
- **Hoses:** `HoseSwing` swings the `hose` node between its fixed ends, `hose_in` and `hose_out`, and bends it round helmets and arms at the points `hose_way_0` to `hose_way_7`. `ArmourModel.wear` adds it.

Shoulder plates of one maker meet helmets, collars and chest plates of every other, so `client/gear/shoulder_cap.gd` rocks and slides a plate away from whatever is beside it (`head_room.gd` measures how wide those are). A plate that should move like that belongs in the part named `shoulder`, and nothing that sits low on the arm does. Under an earned jacket the game leaves out the suit that `jacket_fit.gd` says is covered; `jacket.py` writes that file.
