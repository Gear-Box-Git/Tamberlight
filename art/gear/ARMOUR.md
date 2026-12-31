# Armour models

One `.glb` per piece: `client/assets/gear/armour/<maker>_<weight>_<slot>.glb`, six slots (helmet, chest, arms, legs, boots, pack), three weights.
Built by `armour_<maker>.py [slot...]` on top of `worn.py`. `armour_dray.py` is the worked example.

Rules that let any piece go with any other:

- Lay plates on the shared skins in `worn.py` (`TORSO_SKIN`, `limb()`, `shoulder()`), never at hand-typed places, so everything can be refitted to another body by changing one table.
- Everything is on the node of the bone it rides on: `head chest spine hips` and, for each side, `upper_arm forearm hand thigh shin foot`. Nothing crosses a joint unless it is on the bone above and stands clear of the one below.
- Space each slot may use, above the pressure suit:
  - **helmet**: above z 1.488, within 0.19 m of the middle line sideways and 0.20 m front to back. The collar goes on `chest`, the rest on `head`.
  - **chest**: torso from z 0.93 to 1.46 (shoulder straps up to 1.486). At the back, between 140 and 220 degrees, no more than 16 mm thick. Nothing beyond x 0.215 above z 1.20, to leave room for arms.
  - **arms**: upper arm and forearm down to t 0.86. Shoulder pieces stay outside x 0.135.
  - **legs**: thigh from t 0.18, shin from t -0.12 to 0.74.
  - **boots**: shin from t 0.78, foot, forearm from t 0.88, hand.
  - **pack**: behind y -0.136 (export moves it back another 12 mm to clear every back plate), z 0.88 to 1.62, within 0.26 m sideways. Hoses or straps may come forward over the shoulder between x 0.125 and 0.165 or outside the helmet space.
- A piece is under 24,000 triangles. Keep text small and rare.
- `check_armour.py` looks for pieces of different slots passing through each other, for every pair of makers, more than 5 mm deep. The powered suit is only worn whole, so it is left out. It also checks that a set's outline gives away its maker. It looks at the standing pose only.
