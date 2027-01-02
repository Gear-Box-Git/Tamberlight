class_name TryList
extends RefCounted
## Every way to play that the test menu can put you at the start of.
##
## To add one, add a row: "title", "about" (what it is), "asks" (what the server does, in order; see
## `TestAsk` in crates/tl-core/src/test.rs) and "then" (what to do once there). `needs` is a
## `--preview` name, and `file` a script that comes with the feature. Until both are there, the row
## says that it is not in this version yet. A row with crates asks for a ship that holds them, because a first ship may not.

const ALL: Array[Dictionary] = [
	{"title": "Your first day", "about": "The arrivals hall at Corrin, where a new player chooses a job and the small ship that comes with it.", "asks": [["mend"], ["empty"], ["begin"]],
		"then": "Choose a job, then follow the guide to your ship. Start this again to try another one."},
	{"title": "First delivery", "about": "The courier's first job, in the hangar beside the ship you have.", "asks": [["ship", "pad/5/0"], ["foot", "corrin_hangar/term_jobs"]],
		"then": "Take the job at the board in your hangar, then follow the guide. Begin a new test world to do it a second time."},
	{"title": "The dock crew", "about": "In a hangar at Corrin with your ship, and four crates for the clinic in Vantry.", "asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "pad/5/0"], ["foot", "corrin_hangar/term_ship"], ["job", "clinic_filters"]],
		"then": "Stand back and watch: people come in, carry the crates aboard and strap them down. Then fly to Vantry, where they take them to the clinic. You can still carry one yourself."},
	{"title": "Clothes", "about": "At the outfitter in Vantry with 50,000 credits.", "asks": [["mend"], ["money", 50000], ["foot", "vantry/term_outfitter"]],
		"then": "Take your helmet off, then look at the clothes on the counter. Try things on, pick colours, buy and wear. Your clothes in the menu changes them anywhere. Corrin Ring's outfitter sells other things."},
	{"title": "Scars and the clinic", "about": "At the clinic in Vantry with two scars and 50,000 credits.", "needs": "fight", "asks": [["mend"], ["money", 50000], ["scar"], ["scar"], ["foot", "vantry/term_clinic"]],
		"then": "Take your helmet off and look at your face from outside. Buy the scar treatment at the counter, and the scars are gone. In play, a bad head wound leaves one."},
	{"title": "Landing at Vantry", "about": "In the air over Vantry, with six crates aboard.", "asks": [["mend"], ["empty"], ["model", "tern"], ["crates", "tea_and_coffee", 6], ["ship", "flight/vantry"]],
		"then": "Call the tower, then follow the green lights down to the pad it gives you."},
	{"title": "Calling your ship", "about": "In a hangar at Corrin, with your ship left at Vantry.", "asks": [["mend"], ["ship", "pad/7/0"], ["foot", "corrin_hangar/term_ship"]],
		"then": "Use the ship desk to have her brought here, then watch her back in through the hangar door."},
	{"title": "Calling a ship in Corrin's hall", "about": "In the arrivals hall at Corrin, with your ship left at Vantry.", "asks": [["mend"], ["ship", "pad/7/0"], ["foot", "corrin_hall/hall"]],
		"then": "Use a ship desk and call her. When you are told her hangar number, take any lift."},
	{"title": "Calling a ship in Vantry's hall", "about": "At the port at Vantry, with your ship left at Corrin.", "asks": [["mend"], ["ship", "pad/5/0"], ["foot", "vantry/arrive_1"]],
		"then": "Walk to the ship hall, north of the street, and use a ship desk. When you are told her hangar number, take any lift."},
	{"title": "Corrin's hangars", "about": "In the arrivals hall, with your ship in Hangar 7.", "asks": [["mend"], ["ship", "pad/5/6"], ["foot", "corrin_hall/hall"]],
		"then": "Take any lift to your hangar, look at the number painted there, fly out, and come back in to land."},
	{"title": "Vantry's hangar pits", "about": "At the port at Vantry, with your ship in Hangar 5, a pit with a roof that slides open.", "asks": [["mend"], ["ship", "pad/7/4"], ["foot", "vantry/arrive_1"]],
		"then": "Walk to the ship hall, take any lift to your hangar, then sit down in her and call the tower to open the roof."},
	{"title": "Calling a ship at Stackhouse", "about": "In the ship hall at Stackhouse, one of seven more stations with hangars, with your ship left at Corrin.", "needs": "outposts",
		"asks": [["mend"], ["money", 50000], ["ship", "pad/5/0"], ["foot", "stackhouse/arrive_1"]],
		"then": "Use a ship desk and call her. When you are told her hangar number, take any lift. Then fly out of her hangar."},
	{"title": "Landing at Ostrell Bastion", "about": "In your ship, 400 metres off the Bastion, with its hangars in front of you.", "needs": "outposts",
		"asks": [["mend"], ["ship", "ostrell_bastion"]],
		"then": "Call the tower, follow the lights into the hangar it gives you, then take its lift to the hall."},
	{"title": "Coming down through the air", "about": "Above Oru's air at 900 metres a second.", "asks": [["mend"], ["ship", "flight/entry"]],
		"then": "Shut the heat panels, keep the belly forward and slow down before the thick air."},
	{"title": "Flying in a dust storm", "about": "Over the middle of Oru's storm.", "asks": [["mend"], ["ship", "flight/storm"]],
		"then": "Go down into the dust and see how she handles."},
	{"title": "Gliding with dead engines", "about": "In a Tern over a salt flat near Vantry, with nothing left in the tank.", "asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "flight/salt"], ["trouble", "NoFuel"]],
		"then": "Keep the nose a little down so she does not stall, circle down over the flat, and lower the legs early: by hand they take 12 seconds."},
	{"title": "The emergency burn", "about": "In a Pick over a salt flat near Vantry, with nothing left in the tank. She has no wings to glide on.", "asks": [["mend"], ["empty"], ["model", "pick"], ["ship", "flight/salt"], ["trouble", "NoFuel"]],
		"then": "Lower the legs. When the warning counts down to nothing, turn the lift engines on: their own small tank sets you down once."},
	{"title": "A jammed flap", "about": "In a Tern over a salt flat near Vantry, with the right flap stuck.", "asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "flight/salt"], ["trouble", "JammedFlap"]],
		"then": "She rolls by herself. Hold the stick against it and land. On the ground, free the flap from outside."},
	{"title": "Heat tiles missing", "about": "In a Tern above Oru's air, with half of her heat tiles gone.", "asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "flight/entry"], ["trouble", "LostTiles"]],
		"then": "Shut the heat panels and slow down high up. She gets hotter than she should."},
	{"title": "Standing out in a dust storm", "about": "On foot in the middle of Oru's storm.", "asks": [["mend"], ["foot", "storm"]],
		"then": "Your helmet shuts by itself. Watch your air run down, look round for lightning in the cloud, and listen for the thunder after it."},
	{"title": "The ice storm on Sill", "about": "In the air inside Sill's ice storm.", "asks": [["mend"], ["ship", "flight/ice_storm"]],
		"then": "Fly out of it, then turn round and look at its white wall. Land inside and step out."},
	{"title": "The metal storm on Hale", "about": "In the air inside Hale's storm of metal dust.", "asks": [["mend"], ["ship", "flight/metal_storm"]],
		"then": "Land and step out. Sparks jump close by, and there is hardly any wind to hear. Climb above it: it is low and dark."},
	{"title": "Ships coming and going", "about": "Parked at Vantry, with the port at work round you.", "needs": "life", "asks": [["mend"], ["ship", "pad/7/0"]],
		"then": "Look from outside with V. Within a few minutes one comes down on a pad nearby or lifts off. Outside Corrin Ring they wait at moorings in space."},
	{"title": "A long burn", "about": "Outside Corrin Ring with full tanks.", "asks": [["mend"], ["ship", "flight/near"]],
		"then": "Open the map, set a course for Oru, open the heat panels and line up."},
	{"title": "Trading", "about": "At Vantry's port desk with 50,000 credits and six crates of lampglass in the hold.", "needs": "trade",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "pad/7/0"], ["crates", "lampglass", 6], ["money", 50000], ["foot", "vantry/term_port"]],
		"then": "Use the desk to sell the crates, buy something else, refine or order."},
	{"title": "Contracts", "about": "At Vantry's job board with money to post one.", "needs": "trade",
		"asks": [["ship", "pad/7/0"], ["money", 50000], ["foot", "vantry/term_jobs_vantry"]],
		"then": "Take work from the board, or post a contract of your own."},
	{"title": "Helping a town", "about": "Vantry is out of medicine and asks everybody for four tonnes. You have four aboard.", "needs": "life",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "pad/7/0"], ["crates", "cold_medicine_tonne", 4], ["event", "relief"], ["foot", "vantry/term_port"]],
		"then": "Listen, then read News on your wrist device. Sell the medicine at the desk and the town thanks you within ten seconds. Or sell nothing and start this again: then it has half a minute left, and ends badly."},
	{"title": "A market evening", "about": "Vantry has too much of something and wants it carried off.", "needs": "life",
		"asks": [["mend"], ["empty"], ["ship", "pad/7/0"], ["money", 50000], ["event", "market_evening"], ["foot", "vantry/term_port"]],
		"then": "News on your wrist device says what to buy and how much. Buy it at the desk. Selling it back takes it off the count again."},
	{"title": "A strike", "about": "Vantry has put down its tools and wants tea and coffee before it talks.", "needs": "life",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "pad/7/0"], ["crates", "tea_and_coffee_tonne", 4], ["event", "strike"], ["foot", "vantry/term_port"]],
		"then": "Sell the tea at the desk, then ask people in the street what they think."},
	{"title": "The tram", "about": "On the tram's platform above Vantry's port.", "asks": [["foot", "vantry/tram_1"]],
		"then": "Wait for a car, walk in when the gate and the doors open, and get off at Old Town, East Wall or The Towers."},
	{"title": "A taxi", "about": "On the taxi stand at the end of the tram platform in Old Town.", "asks": [["money", 50000], ["foot", "vantry/taxi_2"]],
		"then": "Get in when the gate is open, look at the list on the front wall and choose where to fly. If no taxi is there, call one at the yellow post."},
	{"title": "Mining", "about": "In the cutting beside Vantry's pad 2.", "needs": "trade", "file": "res://boot/tool_choice.gd",
		"asks": [["ship", "pad/7/1"], ["foot", "vantry/seam_1"]],
		"then": "Take out the drill to test a seam, warm it with the cutter until it glows, then crack it with the drill."},
	{"title": "Outposts", "about": "The gate of Rimwatch, a fort in Oru's canyon.", "needs": "outposts",
		"asks": [["ship", "ostrell_canyon_fort"], ["foot", "ostrell_canyon_fort"]],
		"then": "Walk round it. The other outposts are listed by moon in this menu."},
	{"title": "A clinic in the dust", "about": "Beside a bed in the clinic at Leeward, on Oru, with your ship on its pad.", "needs": "fight", "asks": [["mend"], ["money", 50000], ["ship", "ostrell_dust_clinic"], ["foot", "ostrell_dust_clinic/bed_med_1"]],
		"then": "Lie down and mend. The surgery desk sells dressings. Any bunk at any outpost can be slept in: if you die near one you lay in last, you wake there. The hospital at the Quiet Lawn wakes you from anywhere once you have lain down in it."},
	{"title": "The vault at False Bottom", "about": "On the landing deck of the smugglers' den in the Grindstone, with your ship on its only pad.", "needs": "outposts",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "false_bottom"], ["foot", "false_bottom"]],
		"then": "Find three keys: one in the watch room behind the sliding shelf, one behind the bar on the lower deck and one at the stall by the stairs. Put them in the vault's lock, wait for it to open, and carry the crates to your ship. No law and no tax reaches this place."},
	{"title": "Sending freight", "about": "At the Harrow depot on Hale with two crates in your hold and 50,000 credits.", "needs": "outposts",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "harrow_depot"], ["crates", "lampglass", 2], ["money", 50000], ["foot", "harrow_depot"]],
		"then": "Carry a crate to one of the four loading docks, then ask at the desk in the office. After two minutes a tug takes it, and it stands on the freight floor in Corrin's hall. The freight desk there sends crates the other way."},
	{"title": "An outpost's shop and repairs", "about": "At the shop desk of a Harrow garage on Oru, with your ship on its pad, six crates of lampglass aboard and 50,000 credits.", "needs": "outposts",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "harrow_garage"], ["crates", "lampglass", 6], ["money", 50000], ["foot", "harrow_garage/term_shop"]],
		"then": "Sell the crates, or buy some and look for them beside the pad. The repair desk mends your ship where she stands, once she has damage."},
	{"title": "First Landing", "about": "The ruins of the first people's camp on Oru, beside your ship.", "needs": "outposts",
		"asks": [["ship", "first_landing"], ["foot", "first_landing"]],
		"then": "Walk from the pad into each wing. In the wing marked WORKS, throw the three old switches along the wall and start the generator. Then two doors that were shut can be opened: at the end of the sleeping wing and of the garden."},
	{"title": "The wreck of the Patience", "about": "In the open hangar of the dead carrier, with your ship on its deck.", "needs": "outposts",
		"asks": [["ship", "the_patience"], ["foot", "the_patience"]],
		"then": "Climb the ladders up to the bridge, then fly out through the hangar door."},
	{"title": "Changing parts at a dock", "about": "In a Tern at Vantry, docked, with 200,000 credits.", "needs": "combat",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "pad/7/0"], ["money", 200000]],
		"then": "Open the systems screen and press Change parts and guns. Choose a bay or a gun mount, and read how she will fly before you buy. The old part lands on the deck beside you, and the dock buys it only if somebody paid for it."},
	{"title": "The engineer's work", "about": "In a Tern in open space, ten kilometres from a raiders' lair.", "needs": "combat",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "flight/raiders"]],
		"then": "Leave the controls and sit down in the engineer's seat. Keys 4 to 9 each give a block of power to one thing, and holding one takes a block away. The systems screen has what to fix first, the shield's sides and the fuel pumps. Alone, she coasts while you work. With a friend at the controls it is a fight."},
	{"title": "Ship combat", "about": "Ten kilometres from a raiders' lair, whole and loaded.", "needs": "combat", "asks": [["mend"], ["ship", "flight/raiders"]],
		"then": "Fly at Cutter's Shelf, straight ahead. They show themselves within a few seconds."},
	{"title": "Board a beaten raider", "about": "In open space with a raider lying dead beside you, her crew aboard and armed. You have a rifle, a pistol and grenades.", "needs": "combat",
		"asks": [["mend"], ["arm", ["ostrell_p9", "ostrell_sp2"]], ["ship", "beaten/wren"]],
		"then": "3 marks her and 1 clamps on. Leave by the airlock, float across and cut her door with F. T draws the rifle. When the last of her crew is out of it, pick up what is in her hold with F, or sit at her controls. Let go of her and land her at a port to sell her. She lies still for three minutes unless you clamp on."},
	{"title": "Bring in a wreck", "about": "In open space off Corrin Ring, nine kilometres from a raider's Wren that was beaten and left.", "needs": "combat",
		"asks": [["mend"], ["ship", "wreck/wren"]],
		"then": "Open Jobs on your wrist device and take Bring in a wrecked Wren. Follow the marker, clamp on, float across, sit at her controls and bring her to Corrin Ring."},
	{"title": "Spread a pirate net", "about": "In open space with a snare net in your hold.", "needs": "combat",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["crates", "snare_net", 1], ["ship", "flight/far"]],
		"then": "Plot a long burn first, to see which way ships go from here. Then pick up the crate with F, leave by the airlock with it and press G to spread it where you float. It stops every ship that burns through it, yours too. Hold on at the hub and press F to cut it loose."},
	{"title": "A gunfight on foot", "about": "In armour at the mouth of the gorge beside Vantry, with a rifle, a pistol and grenades. Four robbers camp behind the scrap ahead.", "needs": "fight",
		"asks": [["mend"], ["arm", ["ostrell_p9", "ostrell_sp2"]], ["foot", "gorge_camp/arrive_1"]],
		"then": "T takes out the rifle and the right mouse button aims. Go from one thing to hide behind to the next. Crouch behind something low and stand up to shoot over it. R loads, G throws, J dresses a wound. Start this again and all of them are back."},
	{"title": "A gunfight, close in", "about": "The same robbers, with a pump shotgun, a very fast short gun and a heavy revolver.", "needs": "fight",
		"asks": [["mend"], ["arm", ["harrow_breaker", "volt_spark", "kettle_pocket"]], ["foot", "gorge_camp/arrive_1"]],
		"then": "T goes from gun to gun. These are for a few steps away, so get in among them. G throws smoke or a grenade to cover you."},
	{"title": "A gunfight from far off", "about": "The same robbers, with a bolt-action long gun, a support gun and a pistol.", "needs": "fight",
		"asks": [["mend"], ["arm", ["cal_sporting", "ostrell_sg8", "volt_sprint"]], ["foot", "gorge_camp/arrive_1"]],
		"then": "Stand close behind a crate and aim over it, and the gun lies still on it. Crouch to hide. Hold Shift while you aim to hold your breath. T changes guns."},
	{"title": "A gunfight with a shell launcher", "about": "The same robbers, with a launcher that lobs small bombs and a shotgun for when they come close.", "needs": "fight",
		"asks": [["mend"], ["arm", ["harrow_tamper", "dray_porter"]], ["foot", "gorge_camp/arrive_1"]],
		"then": "Shells drop as they fly, so aim above them: the marks under the crosshair show how much. They burst behind cover, so shoot past what the robbers hide behind."},
	{"title": "Foot combat and the law", "about": "In the street at Vantry, with guards, townsfolk and a clinic.", "needs": "fight", "asks": [["mend"], ["money", 50000], ["foot", "vantry/npc_street_1"]],
		"then": "T takes out a gun. Shoot at somebody and see who minds. Start this again to be healed, let out and forgiven."},
	{"title": "Stopped by a guard", "about": "In the street at Vantry. A guard has seen something you should not have.", "needs": "fight",
		"asks": [["mend"], ["money", 50000], ["foot", "vantry/npc_street_1"], ["law", "Stopped"]],
		"then": "Pay, talk your way out, let them search or run for it: 1 to 4. Talking works about one time in three here, and running makes every guard come after you."},
	{"title": "Wanted for murder", "about": "In the hangar at Corrin with a price on your head, and guards on their way up.", "needs": "fight",
		"asks": [["mend"], ["arm", ["ostrell_p9", "ostrell_sp2"]], ["money", 50000], ["foot", "corrin_hangar/hangar"], ["law", "Wanted"]],
		"then": "Two guards step out of the lift within a minute. Fight, hide, give yourself up and go to the mine, or pay the fine on your Law page."},
	{"title": "A patrol after you", "about": "At the controls outside Corrin with a murder on your record, and a police ship on its way.", "needs": "fight",
		"asks": [["mend"], ["money", 50000], ["ship", "flight/out"], ["law", "Wanted"]],
		"then": "It comes alongside within a minute and tells you to stop. Hold still and you go to the mine. Fly on and it opens fire. You can fight it, outrun it with the long drive, or pay the fine on your Law page."},
	{"title": "A checkpoint in space", "about": "At the controls outside Corrin in a Crackdown, with a patrol on its round.", "needs": "fight",
		"asks": [["mend"], ["money", 50000], ["ship", "flight/out"], ["law", "Checkpoint"]],
		"then": "It comes past within a minute, scans you and tells you to stop. Hold still and answer with 1 to 4, and it comes alongside. Fly on and you are running, and it opens fire."},
	{"title": "A search at Lockdown", "about": "At the controls outside Corrin in a Lockdown, with a patrol on its round.", "needs": "fight",
		"asks": [["mend"], ["money", 50000], ["ship", "flight/out"], ["law", "Lockdown"]],
		"then": "It tells you to stop within a minute. Hold still, and two officers come in through the door. One looks through the rooms and the hold while the other stays with you, and they leave the way they came. Get up and walk with them if you like. Fly off and you have them to deal with."},
	{"title": "On shift as a marshal", "about": "A captain's badge, and a killing reported 60 metres up the street at Vantry.", "needs": "fight",
		"asks": [["mend"], ["foot", "vantry/npc_street_1"], ["law", "Marshal"]],
		"then": "Follow the mark to the call. The Law page on your wrist shows your rank and who is wanted. Stopping people takes other players, so that part cannot be tried alone."},
	{"title": "A town in Lockdown", "about": "Vantry after a day of killings: heavy guards, more patrols and a tax of 10%.", "needs": "fight",
		"asks": [["mend"], ["money", 50000], ["foot", "vantry/term_port"], ["law", "Lockdown"]],
		"then": "Walk the port and the street. Look at the prices at the port desk, and at how many guards there are now. Start anything else here and it is calm again."},
	{"title": "The prison mine", "about": "Your first day of a sentence in the mine under Hale.", "needs": "fight",
		"asks": [["mend"], ["jail", "cell_1"]],
		"then": "Dig ore at a seam south of the street, then weigh it in at the gate in the hall. Mending and cooking take time off too. Start anything else in this menu and you are free."},
	{"title": "Breaking out of the mine", "about": "At the foot of the lift, serving time, with the old workings ahead.", "needs": "fight",
		"asks": [["mend"], ["jail", "below"]],
		"then": "Go west past the pumps. Warders walk the old workings on rounds that change, with lamps on their brows. Crouch to cover your lamp, stay out of the light and keep rock between you and them: running is heard from far off. If one comes your way, crouch at the wall in the dark and keep still until they are past. Three hatches lead to vents, and one vent is loose. It is another one each time, and other lamps burn. Go close to a hatch and wait: where air moves, dust creeps out from under it. A test world then tells you too."},
	{"title": "Your gear and backpack", "about": "In the lodgings at Corrin beside the gun wall, in armour, with two guns, magazines and grenades.", "needs": "fight", "file": "res://gear/kit/kit_screen.gd",
		"asks": [["mend"], ["arm", ["ostrell_p9", "ostrell_sp2"]], ["foot", "corrin_hall/term_guns"]],
		"then": "Press I. Drag things between yourself, your backpack, the locker and the ground, or press one to choose. 1 and 2 take out your guns. Walk away from the locker and press I again: only what is near you shows."},
	{"title": "Crafting", "about": "At Vantry's port with money and crates.", "needs": "craft",
		"asks": [["empty"], ["model", "tern"], ["ship", "pad/7/0"], ["crates", "ondra_gas", 3], ["money", 50000], ["foot", "vantry/term_jobs_vantry"]],
		"then": "Open the workshop from the job board, empty the crates into it and cook resin."},
	{"title": "Driving a rover", "about": "On Oru's salt flat, with a two-seat rover in front of you and a Tern with her cargo door near by.", "needs": "rovers",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "wild/salt_flat"], ["foot", "wild/salt_flat"], ["rover", "cob"]],
		"then": "Walk to a seat and press F. W, A, S and D drive, Space brakes hard, L goes through the lamps and V shows it from behind. Stop before you get out. Open the Tern's cargo door, drive up the ramp, and take it with you to another moon: it charges in the hold. Start this again to have it brought back to you."},
	{"title": "Loading a rover", "about": "On the salt flat, with a crate of tea on the rover's bed and another in the Tern's hold.", "needs": "rovers",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "wild/salt_flat"], ["crates", "tea_and_coffee", 1], ["foot", "wild/salt_flat"], ["rover", "cob", "tea_and_coffee"]],
		"then": "Walk behind it and press F to take the crate off, and R to strap it on again. Drive with it: the rover is slower to start. Only crates you can carry fit."},
	{"title": "Buying a rover", "about": "By the ship seller's desk at Corrin with your Tern in the hangar and 50,000 credits.", "needs": "rovers",
		"asks": [["mend"], ["empty"], ["model", "tern"], ["ship", "pad/5/0"], ["money", 50000], ["foot", "corrin_hall/term_ships"]],
		"then": "Open the desk, choose the Cob under For sale and buy it. Then choose it under Yours and have it brought to your ship, and take the lift to your hangar. Put away what you do not need, or sell it back."},
	{"title": "A rover on Sill's ice", "about": "On the ice of Sill, where everything weighs less.", "needs": "rovers",
		"asks": [["mend"], ["ship", "wild/frozen_sea"], ["foot", "wild/frozen_sea"], ["rover", "cob"]],
		"then": "Drive over a rise at speed and it flies. It lands on its wheels if you let it. If it ends up on its side, walk up to it and press F."},
	{"title": "A rover in the largest cave", "about": "At the mouth of Cinder Way on Hale, the largest cave there is.", "needs": "rovers",
		"asks": [["mend"], ["ship", "wild/mouth_of_cinder_way"], ["foot", "wild/mouth_of_cinder_way"], ["rover", "cob"]],
		"then": "Turn on the lamps with L and drive in at one mouth and out of the other, about 270 metres."},
	{"title": "Building a base", "about": "On Oru's salt flat, with your ship beside you and money to claim land.", "needs": "bases",
		"asks": [["ship", "wild/salt_flat"], ["money", 1000000], ["empty"], ["model", "tern"], ["crates", "suit_cloth", 1], ["crates", "hull_plate_tonne", 4], ["crates", "copper_wire", 1], ["foot", "wild/salt_flat"]],
		"then": "Open Your bases from the menu, look at the ground here and claim it. Have the drones unload your ship, then put up a tent, a wind tower and a store. Fly off afterwards: Fly there in the same menu sets a course home, and the landing key takes you down beside it."},
	{"title": "The Wick drive", "about": "In open space, far enough from Corrin Ring, with a full rack of glass.", "needs": "wick", "asks": [["mend"], ["ship", "flight/far"]],
		"then": "On your slate's Map page choose Full map and plot a crossing. Then line up and open the engines. Then steer to keep the flame in its ring: done well, it saves glass. Another maker's ship burns another way."},
	{"title": "Interdiction: hold your own", "about": "The same, with raiders near who will put a damper on you.", "needs": "wick", "asks": [["mend"], ["ship", "flight/far"], ["interdict", false]],
		"then": "Plot a crossing and go. When the damper takes hold, steer to keep the flame in its ring until the minute is up. Or give up the crossing, and turn and fight."},
	{"title": "Interdiction: stop a raider", "about": "In a Mastiff, eight kilometres behind a raider who is about to cross away.", "needs": "wick", "asks": [["mend"], ["empty"], ["ship", "flight/far"], ["model", "mastiff"], ["interdict", true]],
		"then": "Put the nose on the ship whose lights are going out and press 5. Keep it there until the flame is out."},
	{"title": "Animals: dune grazers", "about": "On Oru's open country, 45 metres from a grazing herd.", "needs": "animals", "asks": [["mend"], ["foot", "animal/dune_grazer"]],
		"then": "Walk up slowly. Take out the scanner and hold it on one to learn about it. Run or shoot and the whole herd goes."},
	{"title": "Animals: a hunting pack", "about": "45 metres from a pack, with a herd near by.", "needs": "animals", "asks": [["mend"], ["foot", "animal/pack_hunter"]],
		"then": "Stay past thirty metres and they let you be. Come closer and their quills go up. Closer still and they bite."},
	{"title": "Animals: cave crabs", "about": "Inside Threadneedle, a cave on Oru, with crabs ahead.", "needs": "animals", "asks": [["mend"], ["foot", "animal/cave_crab"]],
		"then": "They shy away from your lamp. Corner one and it uses its claws. Fire a gun and they tuck themselves flat."},
	{"title": "Animals: the ice eel", "about": "On the shore of Stillwater, a flooded cave on Oru.", "needs": "animals", "asks": [["mend"], ["foot", "animal/ice_eel"]],
		"then": "It keeps to the pool. Wade in and dive, and it circles closer and closer before it strikes. Leave the water and it stops."},
	{"title": "Animals: gas drifters", "about": "In your ship over Ondra's clouds, with a pod ahead.", "needs": "animals", "asks": [["mend"], ["ship", "animal/gas_drifter"]],
		"then": "Point the nose at one and the ship's scanner reads it. Fly at them and they let out their gas and drop."},
	{"title": "Animals: the Sill giant", "about": "On Sill's ice, 110 metres from the only one there is.", "needs": "animals", "asks": [["mend"], ["foot", "animal/sill_giant"], ["hour", "Noon"]],
		"then": "Scan it, follow it to its geyser, and keep out from under its feet."},
	# Stories. The journal in the menu says what to do next, and Y answers someone who is not in front of you.
	{"title": "Spacewalk", "about": "At the controls in open space, with a whole ship.",
		"asks": [["mend"], ["empty"], ["ship", "flight/far"]],
		"then": "Stand up, leave the cockpit and take the stair down to the docking lobby. The airlock is at its front end. Go in, open the outer door and step out. Hold Alt to hold on to the hull, and O to be flown home."},
	{"title": "Guns and armour", "about": "At the gunsmith in Vantry with 50,000 credits.", "needs": "fight",
		"asks": [["mend"], ["money", 50000], ["foot", "vantry/term_gunsmith"]],
		"then": "Every gun can be tried on the range from the counter before you buy it. Then see to the suits next door. What you cannot carry is kept in the gun locker of your hangar."},
	{"title": "The firing range", "about": "Four lanes by the gunsmith in Vantry, with every gun to try for nothing.", "needs": "fight",
		"asks": [["mend"], ["foot", "firing_range/arrive_1"]],
		"then": "Walk up to a lane and press F to choose a gun. F there again sends the target out to 100 metres and changes guns. Your shots are counted on the screen beside you."},
	{"title": "Mentors", "about": "Learning from another player, and teaching. In your ship outside Corrin Ring.", "needs": "social",
		"asks": [["mend"], ["ship", "flight/near"]],
		"then": "In the menu choose Friends and party, then Mentors, and ask for one. The lesson itself takes a second player, so try that in a shared world."},
	{"title": "Burning with a friend", "about": "Two ships in one long burn. In your ship in open space, far from Corrin Ring.", "needs": "social",
		"asks": [["mend"], ["ship", "flight/far"]],
		"then": "This takes a second player, so try it in a shared world. With a friend within 2 km who has set a course, open the full map and choose to fly along. Then go to travel mode and wait: your drive lights with theirs."},
	{"title": "Story: Second Place", "about": "A rival pilot who wants to beat you.", "needs": "stories",
		"asks": [["mend"], ["ship", "pad/7/0"], ["story", "second_place", ""]],
		"then": "Vex and Fitz are in front of you at the race office. Talk to Vex, then fly the canyon."},
	{"title": "How it ends: Second Place", "about": "The last choice of the story, or close to it.", "needs": "stories",
		"asks": [["mend"], ["story", "second_place", "line"], ["ship", "flight/near"]],
		"then": "Vex is just ahead. Fly up beside him, then answer."},
	{"title": "Story: Cold Hands", "about": "The ice cutters of Sill are falling ill.", "needs": "stories",
		"asks": [["mend"], ["ship", "harrow_ice_rig"], ["story", "cold_hands", ""]],
		"then": "Talk to Noor in her clinic at the ice rig."},
	{"title": "How it ends: Cold Hands", "about": "The last choice of the story, or close to it.", "needs": "stories",
		"asks": [["mend"], ["ship", "pad/7/0"], ["story", "cold_hands", "last"]],
		"then": "Pick up the notices by the wall, then answer."},
	{"title": "Story: Dace Orrin, Alive", "about": "Bring in the man who killed a marshal, or hear him out.", "needs": "stories",
		"asks": [["mend"], ["ship", "pad/5/0"], ["story", "dace_orrin", ""]],
		"then": "Talk to the marshal at her desk beside customs."},
	{"title": "How it ends: Dace Orrin, Alive", "about": "The last choice of the story, or close to it.", "needs": "stories",
		"asks": [["mend"], ["ship", "pad/5/0"], ["story", "dace_orrin", "verdict"]],
		"then": "Talk to the marshal, then answer."},
	{"title": "Story: Lights Still On", "about": "A wreck that has kept its lights on for nine years.", "needs": "stories",
		"asks": [["mend"], ["ship", "odd_lot"], ["story", "lights_on", ""]],
		"then": "Talk to Bek at the bench."},
	{"title": "How it ends: Lights Still On", "about": "The last choice of the story, or close to it.", "needs": "stories",
		"asks": [["mend"], ["ship", "the_patience"], ["story", "lights_on", "choose"]],
		"then": "Talk to those on board, then answer."},
	{"title": "Story: Find the Marrow", "about": "Three clues to a survey ship that is five weeks late.", "needs": "stories",
		"asks": [["mend"], ["ship", "pad/7/0"], ["story", "marrow", ""]],
		"then": "Talk to Sefa at the noodle counter."},
	{"title": "How it ends: Find the Marrow", "about": "The last choice of the story, or close to it.", "needs": "stories",
		"asks": [["mend"], ["ship", "pad/5/0"], ["story", "marrow", "name"]],
		"then": "Read the founding grant and the accounts, then answer."},
	{"title": "Story: Walk the Slow Lorry Home", "about": "A freighter captain's last run before the breakers.", "needs": "stories",
		"asks": [["mend"], ["ship", "harrow_breakers"], ["story", "slow_lorry", ""]],
		"then": "Talk to Abel in the breakers' yard."},
	{"title": "How it ends: Walk the Slow Lorry Home", "about": "The last choice of the story, or close to it.", "needs": "stories",
		"asks": [["mend"], ["ship", "harrow_breakers"], ["story", "slow_lorry", "last"]],
		"then": "Find Abel, then answer."},
]


## Where the player ends up after these asks: "foot" or "pilot". Asks such as the time of day move nobody.
static func context_after(asks: Array) -> String:
	var moves := asks.filter(func(a: Array) -> bool: return a[0] in ["foot", "story", "jail", "begin", "ship", "model"])
	return "foot" if not moves.is_empty() and moves[-1][0] in ["foot", "story", "jail", "begin"] else "pilot"


## Whether it can be tried in this world. `on` says whether a preview is switched on.
static func ready(row: Dictionary, on: Callable) -> bool:
	return (not row.has("needs") or on.call(row["needs"])) and (not row.has("file") or ResourceLoader.exists(row["file"]))


## The start of one of `Game.test_jobs()`: its port, money for goods, and at the controls or on foot.
static func job(j: Dictionary) -> Array:
	var ring: bool = j["station"] == "corrin"
	var out := [["mend"], ["empty"], ["ship", "pad/5/0" if ring else "pad/7/0"], ["money", 50000], ["job", j["key"]]]
	if not j["seated"]:
		out.append(["foot", "corrin_hangar/term_jobs" if ring else "vantry/term_jobs_vantry"])
	return out


## A row's short form as the `TestAsk` that Game.request takes.
static func ask(a: Array) -> Dictionary:
	var value: Variant
	match a[0]:
		"foot", "ship": value = {"type": "Go", "to": a[1], "ship": a[0] == "ship"}
		"model": value = {"type": "Ship", "model": a[1]}
		"event": value = {"type": "Event", "kind": a[1]}
		"mend": value = "Mend"
		"scar": value = "Scar"
		"trouble": value = {"type": "Trouble", "value": a[1]}
		"rover": value = {"type": "Rover", "model": a[1], "load": a[2] if a.size() > 2 else null}
		"arm": value = {"type": "Arm", "guns": a[1]}
		"jail": value = {"type": "Jail", "at": a[1]}
		"law": value = {"type": "Law", "value": a[1]}
		"upright": value = "Upright"
		"empty": value = "EmptyHold"
		"money": value = {"type": "Money", "amount": a[1]}
		"crates": value = {"type": "Crates", "good": a[1], "count": a[2]}
		"story": value = {"type": "Story", "story": a[1], "chapter": a[2]}
		"interdict": value = {"type": "Interdict", "runaway": a[1]}
		"hour": value = {"type": "Hour", "value": a[1]}
		"job": value = {"type": "Job", "key": a[1]}
		"skip": value = "Skip"
		"begin": value = "Begin"
		"safe": value = {"type": "Safe", "on": a[1]}
	return {"type": "Test", "value": value}
