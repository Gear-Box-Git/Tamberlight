# Vehicles

`build.py` makes the Cob, Dray & Sons' two-seat rover, with the ship kit, and writes `client/assets/vehicles/cob/`:
three detail levels and `cob.json` (seats, hubs, suspension, steering, lamps, crate place, boxes to bump into).

```
pip install -r art/ships/requirements.txt
python art/vehicles/build.py            # a few seconds
python art/vehicles/test_cob.py         # limits, nodes, full lock and travel, triangles
```

Seats are low: the hip point is 0.42 m above the footwell (`floor` in each seat), so that a helmet clears the cage
and the whole rover stays under 1.85 m for the Tern's and Relay's cargo doors.
