"""The encounter builder's templates: small building blocks, each adding a few
weenies, rows and emote sets to a draft at the node picked.

Each is a function `fn(draft, at, **values)` that changes the draft and returns
what it did in plain sentences. A template asks only for what it needs (a name,
a signal, an event, counts).

Every mechanic one relies on was read in ACE's source (ACEmulator/ACE @ aadedb3,
commit 212e05e; paths under `Source/ACE.Server/`). `draft.py`'s docstring has
the generator counts and the emote set picking; the rest:

* **A new generator** is a Generic weenie (WeenieType 1, a plain WorldObject),
  made as ACE-World's own generators are made: of the 1,425 Generic generators in
  ACE-World-16PY-Patches, 1,389 carry Setup 0x0200026B, Icon 0x06001066,
  PhysicsState 1044 (Ethereal, IgnoreCollisions, Gravity), Stuck, IgnoreCollisions
  and Visibility True. Visibility True means ACE sends it to no player's client
  unless that player has `/adminvision` on (`WorldObjects/Player_Tracking.cs:58-60`).
* **When a generator spawns.** Every generator is updated from the moment it
  enters the world (`WorldObjects/WorldObject_Tick.cs:72-79`), but starting it
  (`WorldObject_Generators.cs:631-649, 474-496`) makes its rows at once only for
  a Container that is not a Creature, or for an event generator with no
  RegenerationInterval (`:490-491`). A Generic weenie is a plain WorldObject
  (`WorldObjects/GenericObject.cs:9`), not a Container: its InitGeneratedObjects
  are made by its first regeneration, which comes as soon as it is in the world
  when its RegenerationInterval (float 41) is above 0 (the time of the next one
  starts at 0, `Entity/Landblock.cs:501`) and again every that many seconds
  (`WorldObject_Tick.cs:121-128`). With an interval of 0 there is no
  regeneration at all (`WorldObject_Tick.cs:77-78`): a Generic generator with no
  event then makes nothing, not even its first spawn, until a Generate (72)
  emote (`WorldObjects/Managers/EmoteManager.cs:369-373`,
  `WorldObject_Generators.cs:655-687`) or an activation with ActivationResponse
  Generate (`WorldObject_Use.cs:111-113, 182-186`) tells it to.
  (`EmoteManager.cs` is under `WorldObjects/Managers/`, `QuestManager.cs` and
  `EventManager.cs` under `Managers/`, wherever they are cited below.)
* **An event generator** follows its event only with GeneratorEvent (string 34)
  *and* GeneratorTimeType (int 142) Event (3) (`WorldObject_Generators.cs:343-359,
  398-415`). The generator looks at its event every 5 seconds and acts only when
  two looks in a row agree (`:436-469`, `WorldObject_Tick.cs:110-117`), so it
  follows a StartEvent or StopEvent 5 to 10 seconds later. When the event starts
  it starts the generator, which with a RegenerationInterval of 0 makes Init then
  (`:490-491`), unless a GeneratorInitialDelay is set: with interval 0 that
  stops it making anything (`_BASICS`); when it stops,
  GeneratorEndDestructionType (int 145) says what becomes of what it made:
  Destroy (2) removes it, Kill (3) kills it, Nothing (1) leaves it
  (`:436-469, 509-513, 536-556`). An event the server's table lacks leaves the
  generator running as if unbound (`:405-406`), so the event file can be written
  with it (off by default: the server may have the event already).
* **Hearing a signal.** A LocalSignal (88) is heard by every object on the
  landblock, but the sender itself, whose HearLocalSignals (int 290) is not 0 and
  that is within its own HearLocalSignalsRadius (int 291) of the sender
  (`Entity/Landblock.cs:985-999`); the hearer runs its ReceiveLocalSignal (37) set
  whose quest is the signal, ignoring case (`EmoteManager.cs:2055-2058,
  1525-1526`). A weenie already running another of its emote sets does not
  start a new one (`EmoteManager.cs:1584`): a signal that arrives then is lost.
  New listeners get a radius of 20, the value 217 of ACE-World's 276 listening
  generators use.
* **Removing a weenie.** DeleteSelf (77) destroys the object running it
  (`EmoteManager.cs:313-324`, `WorldObjects/WorldObject_Decay.cs:150-167`): no death,
  no corpse, no loot. A generator destroyed runs its GeneratorDestructionType
  (int 103) on what it made (`WorldObject.cs:882-888`, `WorldObject_Generators.cs:527-556`):
  Destroy destroys everything it made that is still alive (dead creatures are
  left, `Entity/GeneratorProfile.cs:604-615`), Kill kills it. Anything destroyed
  tells the generator that made it, whose row is freed to be made again
  (`WorldObject.cs:879-880`, `WorldObject_Generators.cs:562-584`,
  `GeneratorProfile.cs:526-564`). No emote resets a generator in place
  (`ResetGenerator` is called only by chests, `WorldObjects/Chest.cs:258`): "stop"
  is DeleteSelf, and a generator above it makes a fresh one.
* **Counting deaths.** A creature's Death (3) set runs as it dies
  (`WorldObjects/Creature_Death.cs:123`, `EmoteManager.cs:1998-2008`). The *My*
  quest emotes act on the object running them when it is a Creature
  (`EmoteManager.cs:59-63, 1860-1887`): StampMyQuest (81) adds one solve to a
  registry kept in the creature's memory, with no quest table row needed
  (`Managers/QuestManager.cs:33, 144-167, 172-215, 281-291, 484-488`);
  InqMyQuestSolves (82) runs the QuestSuccess (12) set for that quest when the
  solves are at least `min` (`EmoteManager.cs:666-677`, `QuestManager.cs:507-522`),
  nested so it is never lost to a busy set (`EmoteManager.cs:1559-1591`); `min`
  starts at how many of that creature the folder's rows have alive at once
  (`model.made_alive`), so a row making 2 is waited on for 2 deaths, not 1, and
  a death after the count is cleared starts a new count; he may choose another
  number afterwards (`set_deaths`: 1 upward, and above what is made only where
  the generator makes them again, `model.ever_made`);
  EraseMyQuest (83) clears it, and does nothing for a quest never stamped
  (`QuestManager.cs:407-430`): the reset signal's set erases every mark. A controller is a
  Creature-class weenie (WeenieType Creature, `Factories/WorldObjectFactory.cs:51-52`).
  After sending it counts again, or - "Once, then remove the generator" - it sends its
  generators a signal of its own on which each deletes itself, then deletes itself
  (`set_deaths`; the lines read in ACE are over `once_signal`).

* **A player check** is the author's own pair, its values copied; no emote asks whether a player is
  near, so it is built on a monster waking. What makes it work:
  - *The checker notices a player.* A Creature is a monster when it is Attackable
    or has a TargetingTactic (int 68) (`WorldObjects/Monster.cs:39-48`, set as it
    is made, `Creature.cs:138`); the checker is not attackable but has
    TargetingTactic 41, so it is one. A player near a monster wakes it when the
    player moves (`Player_Monster.cs:17-30`, called from `Player_Tick.cs:494` and
    `Player_Location.cs:762`) and, when the monster is made, 0.75 s after it
    enters the world (`WorldObject_Networking.cs:1468-1476`,
    `Monster_Awareness.cs:335-371`), so a player standing still is still found by
    each new checker. Either way the distance is its VisualAwarenessRange (float
    31, times the server's `mob_awareness_range`, `Monster_Awareness.cs:398-411`),
    and `AlertMonster` wakes it if it is idle and has no Tolerance (int 67) that
    excludes it (`Creature_Combat.cs:1121-1151`): the template sets none. Waking
    runs the NewEnemy (17) set (`Monster_Awareness.cs:29-40`,
    `EmoteManager.cs:1967-1972`). Not counted: a player who is not Attackable,
    teleporting or hidden (`Player_Monster.cs:19`, `Monster_Awareness.cs:353-354`).
    What a monster sees includes a player's combat pets and faction monsters
    (`Physics/Common/ObjectMaint.cs:405-416`), and those wake it too. The checker
    is shown to no player but an admin in `/adminvision` (Visibility,
    `Player_Tracking.cs:58-60`); awareness does not use what is sent.
  - *It is made again.* DeleteSelf frees its generator row (`WorldObject.cs:879-880`,
    `GeneratorProfile.cs:526-564`), which waits the row's `delay` (0.5 s) before it
    may be picked again (`GeneratorProfile.cs:120-125, 563`); the generator picks
    every RegenerationInterval (0.5 s, `WorldObject_Tick.cs:121-128`). A Creature
    generator makes nothing when it starts, only at its first regeneration
    (`WorldObject_Generators.cs:473-495`).
  - *The generator's heartbeat.* A Creature's heartbeat, every HeartbeatInterval
    (float 1; the first one 0-5 s after it is made, `WorldObject_Tick.cs:40-66`),
    runs its HeartBeat (5) set (`Creature_Tick.cs:14-35`) unless it is awake
    (`EmoteManager.cs:1904-1914`): the generator is never a monster (not attackable,
    no TargetingTactic), so never awake. A HeartBeat set with a style and substyle
    runs only in that stance and motion (`EmoteManager.cs:1531-1537`); a Creature
    starts NonCombat, Ready (`Creature.cs:140`).
  - *Counting beats.* The quest emotes' message is "name@comment": everything from
    the `@` is dropped (`QuestManager.cs:491-503`), but the QuestSuccess or
    QuestFailure set run is the one whose quest is the whole message
    (`EmoteManager.cs:620-635, 666-677, 1520-1524`). InqMyQuest (80) succeeds when the
    quest is stamped and cannot be solved now (`EmoteManager.cs:620-635`); with no
    row of that name in the server's quest table it can never be solved
    (`QuestManager.cs:266-276, 333-339`), so it succeeds once stamped. InqMyQuestSolves
    (82) compares the stamps with the action's `min` and `max` (`QuestManager.cs:507-525`);
    the "@2-100" in the message is a comment. StampMyQuest and EraseMyQuest act on
    the generator itself (`EmoteManager.cs:1860-1887`). **If the server's quest table
    has a quest named "Timer" or "UnlockHeartBeat"**, its timer and solve limit
    apply (`QuestManager.cs:172-215, 281-292, 333-360`) and the check may never
    give up: the template says so.
  - *Giving up.* StopEvent (24) stops each event (`EmoteManager.cs:1292-1295`); an
    action's `delay` is waited before it runs (`EmoteManager.cs:1624-1633`), so the
    three signals go a second apart; the generator does not hear its own signal
    (`Entity/Landblock.cs:985-999`). It has no GeneratorDestructionType, as his has
    none (Nothing: `WorldObject_Generators.cs:536-556`): the checkers go because
    they hear the signal themselves.
  The generator, its stats, skills and body parts are ACE-World's own "Stopgap"
  controller's (73224 Present Raids Stopgap in ACE-World-16PY-Patches), which his
  matches; the checker's body parts are the same with no damage.

* **An existing generator started or stopped by a signal** (`start_on_signal`,
  `stop_on_signal`). A generator with InitGeneratedObjects 0 is not "powering up"
  (`WorldObject_Generators.cs:474-496`), so each Generate emote is one pass over its
  rows (`:655-677`); with no RegenerationInterval it has no regeneration tick
  (`WorldObjects/WorldObject_Tick.cs:72-79`). A generator the server has disabled
  (its event is off) ignores Generate (`WorldObject_Generators.cs:659`).
* **A creature whose death brings more** (`on_death_spawn`). Any weenie with
  generator rows is a generator, a Creature too (`WorldObject_Generators.cs:27,
  41-51`, built for every WorldObject, `WorldObject.cs:112, 131`). Its Death set runs
  as it dies, before the corpse (`WorldObjects/Creature_Death.cs:123-135`). The
  template builds what the author's own content mostly does: the creature sends a
  LocalSignal on death and a signal generator elsewhere hears it. ACE also allows
  the shorter way his content uses once - generator rows on the creature itself
  and a Generate (72) action in its Death set (`Managers/EmoteManager.cs:369-373`):
  the rows are made at once (`Entity/GeneratorProfile.cs:164-167, 190-225`) and
  outlive the creature, whose destruction runs its GeneratorDestructionType, by
  default nothing (`WorldObject.cs:882-888`, `WorldObject_Generators.cs:527-556`).
  `on_death_spawn` builds the first; the second is `creature_spawns` and
  `death_generate`, offered apart.
* **A creature that spawns** (`creature_spawns`). A Creature is not started as
  other generators are (`WorldObject_Generators.cs:490-491`: a Container that is
  a Creature makes nothing in `StartGenerator`), so its rows are first made at
  its first regeneration, which comes as soon as it is in the world when it has
  a RegenerationInterval above 0 (`WorldObjects/WorldObject_Tick.cs:72-79`: the
  time of the next one starts at 0; `Entity/Landblock.cs:501`), and again every
  interval; with an interval of 0 it has no regeneration at all and makes its
  rows only on a Generate emote. So the template gives a creature that has none
  a RegenerationInterval.
* **What a creature drops** (`draft.add_drop`): `model.py`, "What a creature drops".
* **The small signal templates** (`hear_…`, `death_…`), one emote action each,
  added to the set the weenie already has for that occasion (`draft.add_actions`):
  - LocalBroadcast (17) sends its message as a system chat line to every player
    who can see the weenie (`Managers/EmoteManager.cs:848-852`).
  - PhysScript (7) plays the PlayScript in the action's `p_Script` on the weenie
    itself, at the speed in `extent` (`EmoteManager.cs:1087-1090`,
    `WorldObjects/WorldObject.cs:695-698`).
  - StartEvent (23) and StopEvent (24) carry the event in `message`
    (`EmoteManager.cs:1287-1295`).
  - OpenMe (116) opens the Door, or the Container, that runs it
    (`EmoteManager.cs:1069-1076`, `WorldObjects/Door.cs:119-142`): a Door weenie
    that hears a signal can open itself. It shuts again only when something
    closes it: `Door.Open()` with no opener starts no timer (`Door.cs:132-133`).
  - Activate (15) activates the weenie's ActivationTarget if it has one, else
    the generator that made it (`EmoteManager.cs:81-94`). The target is set by a
    landblock link: an instance linked under a Door, a Switch or a PressurePlate
    gets that parent as its target (`Door.cs:247-250`, `Switch.cs:93`,
    `PressurePlate.cs:46`, `WorldObject_Links.cs:48`). Activating a door uses it
    (it opens if it is not locked, `WorldObject_Use.cs:71-141`, `Door.cs:86-117`);
    activating a generator whose ActivationResponse (int 83) has Generate makes
    one pass over its rows (`WorldObject_Use.cs:111-113, 182-186`). A creature a
    generator made has no link, so there it reaches the generator.
* **A placeholder** (`placeholder`) is a whole weenie a server loads, standing in
  for one not made yet. ACE makes an object for any weenie whose type is not
  Undef (`Factories/WorldObjectFactory.cs:27-39`); a Creature makes for itself any
  attribute or vital its weenie lacks (`WorldObjects/Creature.cs:77-108`), so no
  table is *required*, but what the client draws for a weenie with no Setup is not
  ACE's to say. So a stub is a known-good weenie under the name given: an item is
  ACE-World's 35186 Hulking Rabbit Pelt (the smallest Generic item in
  ACE-World-16PY-Patches that can be picked up), property for property; a
  creature is a human (Setup 0x02000001 and its tables) with the Stopgap
  controller's attributes, vitals, skills and body parts and a plain creature's
  physics (ACE-World's 7 Drudge Skulker: PhysicsState ReportCollisions and
  Gravity, Stuck), level 1, but not Attackable - except a Scripted fight's wave or boss
  creature, made Attackable (`attackable`, decision 4: "/smite all"
  kills only a creature that is Attackable, `Command/Handlers/AdminCommands.cs:719`,
  so a fight of placeholders could not be played through). Its WCID comes from the project's
  Placeholders band where it has one, else from the band of what it stands in
  for, and its file goes into the project's Weenies/Placeholders folder
  (`core/projectfolders.py`): the author's, "create a placeholders folder and
  band for them".
* **His own generator pairs** (three, from his own weenies, their values copied;
  each helper is a Creature because the mechanic needs one - a monster's
  awareness for the checker and the counters, a creature's own quest registry or
  a creature generator's regeneration for the generators - and wears the human
  Setup his do; none is seen but in `/adminvision` or can be attacked, but the
  arrival generator given a line, drawn tiny instead, below):
  - *Starts when a player arrives* (`arrival_start`; his "Room 1 Start Gen" and
    "Room 1 Start"). The checker is the player check's, waking on a player
    (above). The creature it wakes for is the emote's target
    (`Creature_Combat.cs:1149-1150`, `WorldObjects/Monster_Awareness.cs:29-35`,
    `EmoteManager.cs:1970-1973`). The generator is a Creature that hears the
    checker's signal and asks its own registry whether the room is started:
    InqMyQuest (80) acts on the creature running it (`EmoteManager.cs:1863-1881`)
    and succeeds when the quest is stamped and cannot be solved now
    (`:620-634`); with no row of that name in the server's quest table a quest
    can never be solved (`Managers/QuestManager.cs:334-340`), so it fails until
    stamped and succeeds ever after. Its QuestFailure set - the one whose quest
    is the whole message, comment and all (`EmoteManager.cs:633`) - broadcasts,
    sends the start signal and stamps the mark (StampMyQuest, kept in the
    creature's memory: `QuestManager.cs:33, 144-167, 484-488`); the off signal
    erases it (`:407-430`). A zero-delay set runs to its end at once
    (`EmoteManager.cs:1623-1640`). **The line told to players** (the "and says"
    text, when one is typed) is a LocalBroadcast from the generator, sent to
    every player whose client knows the generator (`EmoteManager.cs:849-853`,
    `WorldObject_Networking.cs:1415-1445`) - but skipped for each player while
    the sender has Visibility true, unless the player is in `/adminvision`
    (`:1439-1440`). A Visibility generator's line reached no player, so a
    generator given a line is not hidden by Visibility: it is drawn at a
    hundredth of its size (DefaultScale 0.01), with UiHidden and the Setup his
    own Room 1 controller uses (0x02000D79), as the Scripted fight's Taunt
    Controller and ender are (`fightchance.make_controller`, `fightends`). A
    DirectBroadcast could not do it: the set runs on hearing the checker's
    signal, so its target is the checker (`Landblock.cs:986-999`,
    `EmoteManager.cs:2056-2059`), not a player (`:327-334` sends only to a
    player target). Nothing else Visibility does touches it (`grep` at
    7aab12b: tracking, broadcasts, combat pets' targets, which skip it as not
    Attackable anyway, `CombatPet.cs:108`). With no line typed the generator is
    written as before, Visibility and all. It keeps one checker, made 0.05 m above the
    generator: the row is where_Create Specific (4)
    with obj_Cell_Id 0 and origin_Z 0.05 (`CHECKER_LIFT`), which ACE reads as an offset
    from the generator's Location (`Spawn_Specific`, `Entity/GeneratorProfile.cs:
    321-350` at 7aab12b: no ObjCellId, so `Generator.Location` plus OriginX/Y/Z,
    turned by the generator's rotation under use_generator_rotation_offset, on by
    default, `Managers/PropertyManager.cs:608`; an offset straight up is not changed by
    a turn about the vertical; the facing the row's angles, W 1, times the
    generator's only for GeneratorType Relative; then VerifyLandblock and, outdoors,
    VerifyWalkableSlope, `:346`, `:428-447`). OriginX and OriginY are written 0, not
    left out: `Location.PositionX + Biota.OriginX ?? 0` adds before the `??`, so a
    null offset would put the checker at x 0 (`:344`). It was OnTop (`Spawn_Default`,
    `:296-299, 419-427`: the generator's own Location): a Start Gen with a line was
    read standing 0.0003 m under the floor after its first spawn, where a full-size body is
    refused in strips of the room, so its later checkers were never made and the
    fight started once a landblock load. A fight saved before this keeps OnTop until
    saved again; the Landblock editor warns where that row will not be made again
    (`core/placeworld.py`, `start_checker`).
  - *Counts the players in an area* (`count_players`). The generator scatters counters within its
    GeneratorRadius (float 43) of itself (where_Create Scatter,
    `GeneratorProfile.cs:288-289, 352-393`). A counter is a checker whose
    NewEnemy set asks the *player who woke it* about a mark: InqQuest (21) and
    StampQuest (22) act on the emote's target when there is one
    (`EmoteManager.cs:1883-1885`). A player's stamp is written to the character
    and kept (`QuestManager.cs:135-147, 172-193`): with no quest of the mark's
    name in the server's quest table it never runs out, so a player is counted
    once until something erases the mark; with one, its MinDelta is how long
    before the player counts again (`QuestManager.cs:334-361`). A counter with no
    VisualAwarenessRange sees 18 (`Monster_Awareness.cs:377`). A combat pet wakes
    a counter too and has a registry of its own, so it is counted as a player
    would be, once per pet (`QuestManager.cs:140-141`).
  - *Starts an event by player count* (`count_starts`; his "HoshEventCounter").
    On each "plus one" it stamps a count on itself (StampMyQuest, one more each
    time: `QuestManager.cs:172-215`) and asks which band the count is in, the
    highest band first: InqMyQuestSolves compares the count with the action's
    `min` and `max` (`:507-522`) and runs the QuestSuccess or the QuestFailure
    set named for the whole message (`EmoteManager.cs:667-677`), nested, so the
    chain runs to its end at once (`:1559-1591, 1623-1640`). Success starts the
    band's event; failure asks the next band down, and the last failure starts
    the lowest band's event unasked. A band may also stop events (StopEvent, 24,
    the same action a "stop an event" signal writes), written before its
    StartEvent in the band's own set: empty unless he names some, since a band
    should not stop what another started by default. StartEvent (23) turns on an event that is
    Off or Enabled and does nothing for one that is Disabled or that the server
    does not have (`Managers/EventManager.cs:40-67`); event names are matched
    whatever their case (`EventManager.cs:22`). His also carries GeneratorEvent
    and GeneratorTimeType Event with no generator rows: those govern what a
    generator makes (`WorldObject_Generators.cs:343-359`), and a weenie with no
    rows is no generator (`:27, 41-51`), so they are not written - nothing read
    in ACE makes a weenie exist only while an event runs but being made by an
    event generator, which is how to hang this one.
* **The generator kinds** (`camp`, `one_shot`, `pick_one`, `boss_adds`, `reward`;
  a wave is the signal generator, above):
  - *A camp.* When something a row made is destroyed the row is told
    (`WorldObject.cs:879-880`, `WorldObject_Generators.cs:562-584`), the thing is
    taken off its count and the whole row cannot be picked for its `delay`
    seconds (`Entity/GeneratorProfile.cs:104-125, 539-563`: each destruction
    starts the wait again); the generator picks again at its next regeneration
    (`WorldObjects/WorldObject_Tick.cs:121-128`).
  - *Once.* The row is told only of a Destruction or a PickUp
    (`WorldObject.cs:880`, `Player_Inventory.cs:1092, 1627`,
    `Entity/Landblock.cs:880`) and frees a place only when that is what its
    when_Create asks for, the two taken for each other
    (`GeneratorProfile.cs:526-563`). Nothing ever tells it of a Death (4), so a
    row whose when_Create is Death keeps counting what it made after it is gone
    and is never made again; 98 generator rows in ACE-World-16PY-Patches are
    written so, and so was this template until Nov 29. Now the row is
    Destruction, so a death frees it, and its `delay` is `model.ONCE_DELAY`
    (1,000,000,000 seconds): a freed row is not picked until `NextAvailable`,
    set to now plus the delay (`GeneratorProfile.cs:120-125, 563`; skipped at
    `WorldObject_Generators.cs:135, 196-202, 265`), so the regeneration every 5
    seconds makes nothing again. What the switch broke: with its place freed, a
    generator that is itself made by another removes itself once all it made
    are gone (`WorldObject_Generators.cs:569-572`: CurrentCreate, `Spawned`
    plus the queue, `GeneratorProfile.cs:64-75`, reaches 0), which frees the
    box's row above it, and that box would make a new one; so the box's row
    that makes it gets the same delay. The wait is reset only by a reset of
    the generator (`GeneratorProfile.cs:616-624`: its destruction directive, an
    event stopping it, an admin's reset) and the generator starts over when
    its landblock loads again. Death rows written before are still read as
    once (`model.freed_again`).
  - *One of several.* Rolled rows are a rising ladder: one roll in [0, the
    ladder's top), and the first row whose rung is above it is made, so a
    row's chance is its rung less the rung before, over the top
    (`WorldObject_Generators.cs:108-175, 177-205, 232-270`).
  - *A reward.* An action's `delay` is waited before it runs
    (`EmoteManager.cs:1623-1636`), and the weenie runs no other set meanwhile
    (`:1584, 1603`); DeleteSelf then destroys the generator and, with
    GeneratorDestructionType Destroy, what it made that is still there (above).
    A thing's own Lifespan (int 267) would remove it too
    (`WorldObject_Tick.cs:99-104, 209-219`), but that is a property of the
    reward's own weenie, which this does not touch.
* **A stopgap (event timer)** (`stopgap`; the author's description, checked against
  ACE-World's own 9265 Aerfalle Keep Stopgap Gen and 9275 Aerfalle's Keep Stopgap!).
  - *The event generator* is 9265's shape: GeneratorEvent the stopgap's own event,
    GeneratorTimeType Event, GeneratorEndDestructionType Destroy, Init and Max 1,
    RegenerationInterval 60 and GeneratorInitialDelay 10. With an initial delay,
    starting it schedules its first regeneration at once the first time and 10 s
    later after that (`WorldObject_Generators.cs:474-496, 498-504`), and that
    regeneration makes Init (`:655-677`). When the event stops - the stopgap's own last
    action, or anything else that stops it - `DisableGenerator` runs its
    GeneratorEndDestructionType (`:436-469, 509-513`): Destroy destroys everything
    each row made that is not a dead creature (`:536-556`,
    `Entity/GeneratorProfile.cs:604-615`). So the stopgap goes with its event, and
    finishing an encounter early is stopping that event.
  - *The stopgap* is an invisible, unattackable Creature with ACE-World's Stopgap
    controller's values (as `controller`), its Template "Stopgap" (9275 carries the
    same word), HeartbeatInterval 5 and one HeartBeat set, style NonCombat and
    substyle Ready, as 9275's: Motion Wave (delay 2), StopEvent of the first event
    (delay the run time), then for each further event a Motion - BowDeep, then Point -
    and its StopEvent, 2 s each, and last a Point and StopEvent of its own event
    (delay 10). A Creature's heartbeat runs its HeartBeat set unless it is awake
    (`WorldObjects/Creature_Tick.cs:35`, `EmoteManager.cs:1904-1914`); a set with a
    style and substyle runs only in that stance and motion (`:1531-1537`), and a
    Creature starts NonCombat, Ready (`Creature.cs:140`); an action's delay is waited
    before it runs (`:1623-1640`), and while a set is running the weenie is busy and
    no other set starts, the next heartbeats' included (`:1584, 1603, 1678-1690`):
    the long wait is one run, not one started every 5 s. The first heartbeat comes
    0-5 s after it is made (`WorldObject_Tick.cs:40-66`). The motions are the author's: he sees in admin vision that the stopgap is working.
  - *Keeping the landblock loaded.* A landblock with no player unloads unless it
    holds a weenie of WCID 80007 (ACE's Landblock KeepAlive): the server tests the
    WCID and nothing else (`Entity/Landblock.cs:59-61, 532-548, 649-650`), and
    clears the flag when the last 80007 leaves (`:671-676`), so a copy of 80007 under
    another WCID would keep nothing loaded. 80007 is referenced, never copied. It
    hangs under a *keep-alive holder*, the shape of ACE-World's own 73210 Landblock
    KeepAlive Gen: a Generic generator with Init and Max 1, GeneratorDestructionType
    Destroy, RegenerationInterval 300 and a Lifespan (int 267). A Generic generator
    with a RegenerationInterval above 0 makes its row at its first regeneration, as
    soon as it is in the world (above, "When a generator spawns"). The holder is a
    second row of the event generator, so when the event stops it is destroyed with
    the stopgap, and a generator destroyed runs its own GeneratorDestructionType
    (`WorldObject.cs:837-893`, `:882-888` `OnGeneratorDestroy`;
    `WorldObject_Generators.cs:527-556`): its 80007 is destroyed too and leaves the
    landblock (`WorldObject.cs:890`, `Landblock.cs:671-676`). The Lifespan is a
    backstop only: every object's heartbeat (5 s when it has no HeartbeatInterval,
    `WorldObject_Tick.cs:47-48`) deletes it once its Lifespan from its creation is
    spent (`WorldObject_Tick.cs:99-104, 209-219`, `WorldObject.cs:115`,
    `WorldObject_Decay.cs:150-167`), which destroys it the same way. It is the whole
    timeline plus a margin, so the landblock outlasts the stopgap a little. The holder's
    row is when_Create Destruction as 9265's is: should its Lifespan run out while the
    event is still on, the event generator makes it again at its next regeneration
    (`GeneratorProfile.cs:526-564`).
* **A new event** (`new_event`, and the event generator's "write its file") is
  the `event` row ACE's own writer writes (`draft.event_sql`,
  `ACE.Database/SQLFormatters/World/EventSQLWriter.cs:24-45`), with no start or
  end time and state **Off** (3): Off is started by StartEvent and stopped by
  StopEvent; Disabled (2) can be neither (`EventManager.cs:52-53, 81-82`). A file
  is written only for an event that the folders read, and the draft, do not
  already define.
"""
import copy
import os
from dataclasses import dataclass, field

from ..projects import CONTROLS, CREATURES, GENERATORS, ITEMS, PLACEHOLDERS
from ..propmeta import ENUMS
from ..weenie.identity import camel
from . import draft as D
from . import model as M
from . import wiring as W
from . import unseen as U

_PI, _PB, _PF = D._PI, D._PB, D._PF
_PS, _PD = D._PS, D._PD
_ET, _CAT = ENUMS["EmoteType"], ENUMS["EmoteCategory"]
GENERIC = ENUMS["WeenieType"]["Generic"]                 # 1
CREATURE = ENUMS["WeenieType"]["Creature"]               # 10: the type a new creature is written with
CREATURE_TYPES = M.CREATURE_TYPES                        # what is a creature: Cow, Vendor, Pet ... too
GENERATE = _ET["Generate"]                               # 72
DELETE_SELF = _ET["DeleteSelf"]                          # 77
LOCAL_SIGNAL = _ET["LocalSignal"]                        # 88
STAMP_MY = _ET["StampMyQuest"]                           # 81
INQ_MY_SOLVES = _ET["InqMyQuestSolves"]                  # 82
ERASE_MY = _ET["EraseMyQuest"]                           # 83
INQ_MY = _ET["InqMyQuest"]                               # 80
STOP_EVENT = _ET["StopEvent"]                            # 24
RECEIVE = _CAT["ReceiveLocalSignal"]                     # 37
LOCAL_BROADCAST = _ET["LocalBroadcast"]                  # 17
PHYS_SCRIPT = _ET["PhysScript"]                          # 7
START_EVENT = _ET["StartEvent"]                          # 23
OPEN_ME = _ET["OpenMe"]                                  # 116
ACTIVATE = _ET["Activate"]                               # 15
DOOR = ENUMS["WeenieType"]["Door"]                       # 19
PLAY_SCRIPTS = ENUMS["PlayScript"]
NEW_ENEMY = _CAT["NewEnemy"]                             # 17
HEARTBEAT = _CAT["HeartBeat"]                            # 5
QUEST_FAILURE = _CAT["QuestFailure"]                     # 13
NON_COMBAT = ENUMS["MotionStance"]["NonCombat"]          # 0x8000003D
READY = ENUMS["MotionCommand"]["Ready"]                  # 0x41000003
DEATH = _CAT["Death"]                                    # 3
QUEST_SUCCESS = _CAT["QuestSuccess"]                     # 12
DESTRUCT = ENUMS["GeneratorDestruct"]                    # Nothing 1, Destroy 2, Kill 3
DESTROY_TYPE = _PI["GeneratorDestructionType"]           # 103
LIFESPAN = _PI["Lifespan"]                               # 267
RADIUS = 70                    # how far a generator hears, where a template asks: his default

# ACE-World's own generator weenie, property by ACE name (module docstring), and the author's defaults for every generator the toolkit makes, wherever it is made: ActivationResponse Emote (int 83 = 2048: activated, it runs its Activation
# emotes, WorldObject_Use.cs:104-106), HearLocalSignals within 70 (ints 290, 291),
# HeartbeatInterval 5 (float 1, also what the server takes when it is unset,
# WorldObject_Tick.cs:47-48) and GeneratorRadius 10 (float 43).
GEN_INTS = [("PhysicsState", ENUMS["PhysicsState"]["Ethereal"] | ENUMS["PhysicsState"]["IgnoreCollisions"]
             | ENUMS["PhysicsState"]["Gravity"]),                          # 93 = 1044
            ("ActivationResponse", ENUMS["ActivationResponse"]["Emote"]),  # 83 = 2048
            ("HearLocalSignals", 1), ("HearLocalSignalsRadius", RADIUS)]   # 290, 291
GEN_FLOATS = [("HeartbeatInterval", 5.0), ("GeneratorRadius", 10.0)]       # 1, 43
GEN_BOOLS = [("Stuck", True), ("IgnoreCollisions", True), ("Visibility", True)]
GEN_DIDS = [("Setup", 0x0200026B), ("Icon", 0x06001066)]


def check_name(kind, text):
    """A signal or event name as his rule has server strings: CamelCase, no
    spaces, no underscores; an event's name may hold an underscore."""
    text = str(text or "").strip()
    if not text:
        raise ValueError(f"Give the {kind} a name.")
    if kind == "event":
        if " " in text:
            raise ValueError(f"Event names are CamelCase, with no spaces (\"{camel(text)}\").")
    elif " " in text or "_" in text:
        raise ValueError(f"{kind.capitalize()} names are CamelCase, with no spaces or underscores "
                         f"(\"{camel(text)}\").")
    return text


def new_generator(d, name, full, regen=0.0):
    """A Generic generator weenie with no rows, made as ACE-World's are, with the author's defaults (GEN_INTS, GEN_FLOATS)."""
    w = d.new_weenie(name, GENERIC, full=full, kind=GENERATORS)
    for n, v in GEN_INTS:
        D.set_prop(w, D.INT, _PI[n], v)
    for n, v in GEN_BOOLS:
        D.set_prop(w, D.BOOL, _PB[n], v)
    for n, v in GEN_DIDS:
        D.set_prop(w, D.DID, _PD[n], v)
    for n, v in GEN_FLOATS:
        D.set_prop(w, D.FLOAT, _PF[n], v)
    if regen:
        D.set_prop(w, D.FLOAT, _PF["RegenerationInterval"], float(regen))
    return w


def hear(d, w, radius, new=False):
    """HearLocalSignals on and a radius, where the weenie has none - or whatever it
    has, for a generator the template itself just made (`new`: its radius then is
    only the default). Returns a sentence when its own radius is kept."""
    if not D.get_prop(w, D.INT, M.HEAR):
        D.set_prop(w, D.INT, M.HEAR, 1)
    have = D.get_prop(w, D.INT, M.HEAR_RADIUS)
    if new or not have or have <= 0:
        D.set_prop(w, D.INT, M.HEAR_RADIUS, int(radius))
        return ""
    if have != int(radius):
        return f"{d.label(w.class_id)} keeps its own HearLocalSignalsRadius of {have}."
    return ""


def _spawns(d, w, spawns):
    said = []
    for wcid, count in spawns or ():
        said += D.add_spawn(d, w.class_id, int(wcid), int(count))
    return said


def _attach(d, at, w):
    if at is None:
        return [f"{d.label(w.class_id)} is spawned by nothing yet: place it with a landblock instance, "
                f"or add it to a generator."]
    if d.peek(at).type in CREATURE_TYPES:
        return creature_spawns(d, at, w.class_id, 1)
    return D.add_spawn(d, at, w.class_id, 1)


def _regen_words(regen):
    return (f"every {regen:g} seconds it makes again whatever has gone" if regen
            else "it never makes more by itself")


# ---- the templates -------------------------------------------------------------

def basic_generator(d, at, name, spawns=(), regen=60.0):
    regen = float(regen)
    w = new_generator(d, name, True, regen)
    if regen:
        said = [f"A new generator {d.label(w.class_id)}: it makes everything its rows say as soon as it "
                f"is in the world, then {_regen_words(regen)} (RegenerationInterval {regen:g})."]
    else:
        said = [f"A new generator {d.label(w.class_id)}: with RegenerationInterval 0 it makes nothing "
                f"by itself, not even when it enters the world (only a regeneration starts a generator "
                f"that is not a container, and it has none). It makes what its rows say only when told: "
                f"a Generate emote, or an activation with ActivationResponse Generate."]
    said += _spawns(d, w, spawns)
    said += _attach(d, at, w)
    return said


def event_generator(d, at, name, event, spawns=(), regen=0.0, end="Destroy", event_file=False,
                    event_state="Off"):
    event = check_name("event", event)
    regen = float(regen)
    if end not in ("Destroy", "Kill", "Nothing"):
        raise ValueError("When the event stops, what it made is destroyed, killed or left.")
    w = new_generator(d, name, True, regen)
    D.set_prop(w, D.STRING, M.GENERATOR_EVENT, event)
    D.set_prop(w, D.INT, M.TIME_TYPE, M.TIME_EVENT)
    D.set_prop(w, D.INT, M.END_DESTRUCT, DESTRUCT[end])
    fate = {"Destroy": "what it made is removed", "Kill": "what it made is killed (corpses, loot)",
            "Nothing": "what it made is left where it is"}[end]
    said = [f"A new event generator {d.label(w.class_id)}: it runs only while the event \"{event}\" is "
            f"on (GeneratorEvent and GeneratorTimeType Event). When the event starts it makes "
            f"everything its rows say"
            + (" within about 10 seconds of its start (the generator looks at the event every 5 seconds "
               "and acts when two looks in a row agree)" if not regen else "")
            + f", then {_regen_words(regen)}; when the event stops, {fate} "
              f"(GeneratorEndDestructionType {end})."]
    if event_file:
        have = d.event_defined(event)
        if have:
            said.append(f"The event \"{event}\" already has a file ({have}): none is written.")
        else:
            f = d.add_event(event, M.EVENT_STATES[event_state])
            said.append(f"A new event file {f.path}: \"{event}\", {event_state} when the server starts"
                        + ("; StartEvent turns it on, StopEvent off." if event_state == "Off" else "."))
    said += _spawns(d, w, spawns)
    said += _attach(d, at, w)
    return said


def signal_generator(d, at, name, signal, stop_signal="", spawns=(), radius=RADIUS):
    signal = check_name("signal", signal)
    stop = check_name("signal", stop_signal) if str(stop_signal or "").strip() else ""
    if stop and M.signal_key(stop) == M.signal_key(signal):
        raise ValueError("The stop signal must differ from the start signal.")
    w = new_generator(d, name, False, 0)
    D.set_prop(w, D.INT, M.INIT_GENERATED, 0)
    D.set_prop(w, D.INT, M.MAX_GENERATED, 0)
    hear(d, w, radius, new=True)
    D.add_actions(w, RECEIVE, signal, [D.action(0, GENERATE)])
    said = [f"A new generator {d.label(w.class_id)}: it makes nothing until it hears \"{signal}\" "
            f"within {int(radius)} of it (HearLocalSignals, radius {int(radius)}); then it makes what "
            f"its rows say (Generate), never more than its MaxGeneratedObjects at once. It never "
            f"makes more by itself."]
    if stop:
        D.set_prop(w, D.INT, DESTROY_TYPE, DESTRUCT["Destroy"])
        D.add_actions(w, RECEIVE, stop, [D.action(0, DELETE_SELF)])
        said.append(f"On hearing \"{stop}\" it deletes itself (DeleteSelf) and, with "
                    f"GeneratorDestructionType Destroy, everything it made that is still alive; a "
                    f"generator above it makes a fresh one at its next regeneration, which waits for "
                    f"\"{signal}\" again.")
    said += _spawns(d, w, spawns)
    said += _attach(d, at, w)
    return said


def wait_for_deaths(d, at, children, done_signal, controller, new_name="", radius=RADIUS,
                    reset_signal=""):
    """Each child signals <Name>Dead on death; the controller counts the deaths
    of each and sends `done_signal` once each has died as many times as the
    folder's generator rows make it (`deaths_made`); on `reset_signal` it
    forgets the deaths counted so far (module docstring)."""
    done = check_name("signal", done_signal)
    reset = check_name("signal", reset_signal) if str(reset_signal or "").strip() else ""
    if reset and M.signal_key(reset) == M.signal_key(done):
        raise ValueError("The signal that forgets the deaths must differ from the one sent when all have died.")
    kids = list(dict.fromkeys(int(c) for c in children or ()))
    if not kids:
        raise ValueError("Pick the children to wait for.")
    controller = int(controller)
    if not d.editable(controller):
        raise ValueError("Pick a building block that is in this folder.")
    base = d.peek(controller)
    if base.type not in CREATURE_TYPES:
        raise ValueError(f"{d.label(controller)} is not a Creature: only a Creature keeps the "
                         f"counts StampMyQuest makes.")
    said = []
    if str(new_name or "").strip():
        w = d.new_weenie(new_name, CREATURE, kind=CONTROLS)
        name, cn, wcid, stamped = w.name, w.class_name, w.class_id, w.last_modified
        made = copy.deepcopy(base)
        made.emotes = []
        made.tables.pop(D.GENERATOR, None)
        made.retarget(wcid)
        made.class_name, made.last_modified = cn, stamped
        made.set_name(name)
        if not D.get_prop(made, D.STRING, D.TEMPLATE):
            D.set_prop(made, D.STRING, D.TEMPLATE, D.LABELS[CONTROLS])
        made.newline = "\n"
        d.weenies[wcid] = made
        w = made
        said.append(f"A new building block {d.label(wcid)}, a copy of {d.label(controller)} without its "
                    f"emotes or generator rows.")
        if at is not None:
            said += D.add_spawn(d, at, wcid, 1)
    else:
        w = d.weenie(controller)
    kept = hear(d, w, radius)
    if kept:
        said.append(kept)
    quests = []
    sigs = death_signals(d, kids)
    names = {M.signal_key(s) for s in sigs.values()}
    tag = D.get_prop(w, D.STRING, _PS["Name"]) or str(w.class_id)
    waits, told = deaths_made(d, kids, (w.class_id, at))
    for kid in kids:
        kw = d.weenie(kid)
        sig = sigs[kid]
        q = f"{camel(tag)}{sig}"
        quests.append(q)
        if D.has_action(kw, DEATH, None, LOCAL_SIGNAL, sig):
            said.append(f"{d.label(kid)} already sends \"{sig}\" on death.")
        else:
            where = D.add_actions(kw, DEATH, None, [D.action(0, LOCAL_SIGNAL, message=sig)])
            said.append(f"{d.label(kid)}: on death it sends \"{sig}\" (LocalSignal) - {where}.")
        D.add_actions(w, RECEIVE, sig, [D.action(0, STAMP_MY, message=q),
                                        D.action(1, INQ_MY_SOLVES, message=quests[0], min=waits[kids[0]])])
    # the check, one count after another: each found reached asks about the
    # next; the last sends the signal and clears every count. A count is the
    # number of deaths the mark has had since it was last cleared: each
    # StampMyQuest adds one, with no limit when the server's quest table has no
    # row of that name (QuestManager.cs:172-215, 281-291, 484-488, fork aadedb3),
    # and InqMyQuestSolves succeeds when it is at least `min` (`max` left unset is
    # no upper limit, QuestManager.cs:507-522; EmoteManager.cs:666-677). With
    # `min` 1 for a creature made twice, the first death passed, the marks were
    # cleared (QuestManager.cs:407-430), and the second death passed again: two
    # signals. `min` is now how many are made, so the second death is the one.
    for i, q in enumerate(quests):
        if i + 1 < len(quests):
            acts = [D.action(0, INQ_MY_SOLVES, message=quests[i + 1], min=waits[kids[i + 1]])]
        else:
            acts = [D.action(0, LOCAL_SIGNAL, message=done)] + [
                D.action(j, ERASE_MY, message=qq) for j, qq in enumerate(quests, 1)]
        D.add_actions(w, QUEST_SUCCESS, q, acts)
    if reset:
        if M.signal_key(reset) in names:
            raise ValueError(f"\"{reset}\" is a child's death signal: it cannot also forget the deaths.")
        D.add_actions(w, RECEIVE, reset, [D.action(j, ERASE_MY, message=q) for j, q in enumerate(quests)])
    said += told
    said.append(f"{d.label(w.class_id)} hears each of those (HearLocalSignals, radius "
                f"{D.get_prop(w, D.INT, M.HEAR_RADIUS)}) and adds one to that creature's count in its own "
                f"memory at each death (StampMyQuest). When every creature's count has reached the number "
                f"made of it (InqMyQuestSolves) it sends \"{done}\" once and sets every count back to 0 "
                f"(EraseMyQuest), so it sends again only after that many more deaths. A creature that comes "
                f"back (its generator makes it again after a death) and dies again counts as one more death, "
                f"the same as one that had not yet died. The counts are in its memory only: if it is deleted "
                f"or its landblock unloads, the count starts again.")
    if reset:
        said.append(f"On hearing \"{reset}\" it forgets every death counted so far (EraseMyQuest for each "
                    f"mark), so after a reset all of them must die again.")
    else:
        said.append("Nothing makes it forget a death part-way: if the players wipe after one child has died "
                    "and the encounter starts over, that child is still counted, unless the reset also "
                    "deletes this building block. Name a signal under \"Forget the deaths on hearing\" to "
                    "clear the count on a reset.")
    return said


def death_signals(d, kids):
    """{WCID: the signal it sends on death for a deaths counter}:
    <Name>Dead, or <Name><WCID>Dead for a second child of the same name
    (`wait_for_deaths`, `recount`)."""
    out, names = {}, set()
    for kid in kids:
        if not d.editable(kid):
            raise ValueError(f"{d.label(kid)} is not in this folder, so it cannot be given a Death emote. "
                             f"One of Base ACE's must be copied into the project first.")
        kw = d.peek(kid)
        sig = f"{camel(kw.name) or kid}Dead"
        if M.signal_key(sig) in names:
            sig = f"{camel(kw.name)}{kid}Dead"
        names.add(M.signal_key(sig))
        out[kid] = sig
    return out


def deaths_made(d, kids, near=()):
    """({WCID: how many deaths of it a deaths counter waits for}, sentences):
    every one the generator rows have alive at once when full, the rows of
    every generator that makes it summed (`model.made_alive`), in the spawn
    tree of the first of `near` (the counter, then the node it is added at)
    that is in one, or the whole folder; 1 for a creature no row there makes.
    Read afresh: a step may have changed rows before it asks."""
    d._applied = None
    enc = d.applied()
    tree = next((t for t in (M.tree_of(enc, w) for w in near if w is not None) if t), None)
    where = "in this tree" if tree is not None else "in this folder"
    waits, said = {}, []
    for kid in kids:
        n, gens = M.made_alive(enc, kid, tree)
        if not gens:
            waits[kid] = 1
            said.append(f"{d.label(kid)}: no generator row {where} makes it, so the counter waits "
                        f"for 1 death of it.")
            continue
        waits[kid] = max(n, 1)
        parts = []
        for g, rows, got in gens:
            each = ", ".join(f"row {s.row + 1} up to {k}" + (f" (probability {s.probability})"
                                                             if s.probability != -1 else "")
                             for s, k in rows)
            full = sum(k for _s, k in rows)
            parts.append(f"{d.label(g)}: {each}" + (f", {got} in all (its MaxGeneratedObjects, less what its "
                                                    f"other rows hold)" if got < full else ""))
        if n == 0:
            said.append(f"{d.label(kid)}: its rows make none ({'; '.join(parts)}: max_Create 0, or a "
                        f"generator whose MaxGeneratedObjects is 0), so it never dies and the counter, "
                        f"waiting for 1 death of it, never sends.")
        else:
            said.append(f"{d.label(kid)}: {n} alive at once when every row {where} is full ({'; '.join(parts)}), "
                        f"so the counter waits for {n} {'death' if n == 1 else 'deaths'} of it.")
        for g, rows, got in gens:
            gp = enc.part(g)
            first = gp.init_generated or 0
            if any(s.probability != -1 for s, _k in rows):
                said.append(f"{d.label(g)} makes {d.label(kid)} on a roll: if the roll does not come, "
                            f"fewer are made and the counter never sends.")
            if 0 < first < got:
                said.append(f"{d.label(g)} makes {first} of everything when it starts (InitGeneratedObjects); "
                            f"the rest come only as it regenerates"
                            + (", and its RegenerationInterval is 0, so they come only when something "
                               "tells it to Generate." if not gp.regen_interval else "."))
    return waits, said


def chain(d, at, name, signal, count=3, radius=RADIUS):
    signal = check_name("signal", signal)
    count = int(count)
    if not 2 <= count <= 50:
        raise ValueError("A chain has 2 to 50 generators.")
    gens = []
    for k in range(1, count + 1):
        w = new_generator(d, f"{name} {k}", False, 0)
        D.set_prop(w, D.INT, M.INIT_GENERATED, 0)
        D.set_prop(w, D.INT, M.MAX_GENERATED, 0)
        hear(d, w, radius, new=True)
        D.add_actions(w, RECEIVE, signal, [D.action(0, GENERATE)])
        gens.append(w)
    said = [f"{count} new generators, {d.label(gens[0].class_id)} to {d.label(gens[-1].class_id)}: each "
            f"makes nothing until it hears \"{signal}\" (radius {int(radius)}), then makes what its rows "
            f"say. Each but the last makes the next, so every \"{signal}\" moves the chain on one step "
            f"(a generator made while the signal is being heard does not hear that same signal: "
            f"Landblock.EmitSignal lists the hearers first). Add to each what that step brings."]
    for a, b in zip(gens, gens[1:]):
        said += D.add_spawn(d, a.class_id, b.class_id, 1)
    said += _attach(d, at, gens[0])
    return said


# ---- the player check (module docstring) ---------------------------------------

# the author's pair, property by ACE name; the checker's and the generator's own
# values first, then what both carry (ACE-World's Stopgap controller's)
_BOTH_INTS = [("ItemType", 16), ("ItemsCapacity", -1), ("ContainersCapacity", -1), ("ItemUseable", 32),
              ("PhysicsState", 6292508), ("RadarBlipColor", 8)]
CHECKER_INTS = _BOTH_INTS + [("TargetingTactic", 41), ("MaxGeneratedObjects", 0),
                             ("InitGeneratedObjects", 0), ("Active", 0)]
CHECK_GEN_INTS = _BOTH_INTS + [("CreatureType", 31), ("Mass", 120), ("Level", 15), ("ArmorType", 0),
                               ("MaxGeneratedObjects", 3), ("InitGeneratedObjects", 2),
                               ("ActivationResponse", 2048), ("ShowableOnRadar", 0),
                               ("PlayerKillerStatus", 16), ("XpOverride", 307)]
_BOTH_BOOLS = [("Stuck", True), ("ReportCollisions", True), ("Ethereal", True), ("Visibility", True),
               ("Attackable", False), ("ReportCollisionsAsEnvironment", True), ("AllowEdgeSlide", True),
               ("AiImmobile", True)]
CHECKER_BOOLS = _BOTH_BOOLS + [("AllowGive", False)]
CHECK_GEN_BOOLS = _BOTH_BOOLS + [("AllowGive", True)]
_BOTH_FLOATS = ([("HeartbeatTimestamp", 0), ("HealthRate", 0.16), ("StaminaRate", 5), ("ManaRate", 1),
                 ("ArmorModVsSlash", 0.9), ("ArmorModVsPierce", 1), ("ArmorModVsBludgeon", 1.1),
                 ("ArmorModVsCold", 0.4), ("ArmorModVsFire", 0.4), ("ArmorModVsAcid", 1),
                 ("ArmorModVsElectric", 0.6), ("UseRadius", 3), ("ObviousRadarRange", 10),
                 ("ResistHealthDrain", 1), ("EmotePriority", 1)]
                + [(n, 1) for n in ("ResistSlash", "ResistPierce", "ResistBludgeon", "ResistFire", "ResistCold",
                                    "ResistAcid", "ResistElectric", "ResistHealthBoost", "ResistStaminaDrain",
                                    "ResistStaminaBoost", "ResistManaDrain", "ResistManaBoost")])
CHECKER_FLOATS = _BOTH_FLOATS + [("HeartbeatInterval", 5), ("RegenerationInterval", 0)]
CHECK_GEN_FLOATS = _BOTH_FLOATS + [("RegenerationInterval", 0.5), ("GeneratorRadius", 5)]
CHECK_DIDS = [("Setup", 0x02000001), ("MotionTable", 0x09000001), ("SoundTable", 0x20000001),
              ("CombatTable", 0x30000000), ("Icon", 0x06001036)]
CHECK_STRINGS = [("Sex", "Male"), ("HeritageGroup", "Sho")]            # the generator's alone
_ATTRIBUTES = [(1, 90), (2, 100), (3, 75), (4, 120), (5, 140), (6, 130)]
_VITALS = [(1, 10, 60), (3, 10, 110), (5, 10, 140)]                    # (type, init, current)
_SKILL_TIME = 633.380416853002                                         # as ACE-World's Stopgap has it
CHECKER_SKILLS = [6, 7]                                                # MeleeDefense, MissileDefense
CHECK_GEN_SKILLS = [6, 7, 13]                                          # and UnarmedCombat
# (key, d_Val, d_Var, b_h, high, middle, low): the same on every quarter
_BODY = [(0, 0, 0, 1, 0.33, 0, 0), (1, 0, 0, 2, 0.44, 0.17, 0), (2, 0, 0, 3, 0, 0.17, 0),
         (3, 0, 0, 1, 0.23, 0.03, 0), (4, 0, 0, 2, 0, 0.3, 0), (5, 2, 0.75, 2, 0, 0.2, 0),
         (6, 0, 0, 3, 0, 0.13, 0.18), (7, 0, 0, 3, 0, 0, 0.6), (8, 2, 0.75, 3, 0, 0, 0.22)]
CHECKER_BODY = (0, 1, 3, 4, 5, 6, 7, 8)                                # his checker's parts, no damage
CHECK_RADIUS = 70                                                      # his HearLocalSignalsRadius
TIMER, UNLOCK = "Timer", "UnlockHeartBeat"                             # his quest words, kept on the generator
TIMER_MAX = 100


def _creature(d, name, ints, bools, floats, skills, body_keys, damage, kind=CONTROLS, label=None):
    """A Creature weenie with these properties and the Stopgap's stats. `kind` is
    the band its WCID comes from: the controllers', unless it is a placeholder;
    `label` its Template, the kind's by default (`draft.new_weenie`)."""
    w = d.new_weenie(name, CREATURE, kind=kind, label=label)
    oid = w.class_id
    for table, owner, values in ((D.INT, _PI, ints), (D.BOOL, _PB, bools), (D.FLOAT, _PF, floats),
                                 (D.DID, _PD, CHECK_DIDS)):
        for n, v in values:
            D.set_prop(w, table, owner[n], v)
    w.tables["weenie_properties_attribute"] = [
        {"object_Id": oid, "type": t, "init_Level": v, "level_From_C_P": 0, "c_P_Spent": 0} for t, v in _ATTRIBUTES]
    w.tables["weenie_properties_attribute_2nd"] = [
        {"object_Id": oid, "type": t, "init_Level": v, "level_From_C_P": 0, "c_P_Spent": 0, "current_Level": c}
        for t, v, c in _VITALS]
    w.tables["weenie_properties_skill"] = [
        {"object_Id": oid, "type": t, "level_From_P_P": 0, "s_a_c": 2, "p_p": 0, "init_Level": 1,
         "resistance_At_Last_Check": 0, "last_Used_Time": _SKILL_TIME} for t in skills]
    parts = []
    for key, val, var, bh, hi, mid, lo in _BODY:
        if key not in body_keys:
            continue
        r = {"object_Id": oid, "key": key, "d_Type": 4, "d_Val": val if damage else 0,
             "d_Var": var if damage else 0}
        for a in ("base_Armor", "armor_Vs_Slash", "armor_Vs_Pierce", "armor_Vs_Bludgeon", "armor_Vs_Cold",
                  "armor_Vs_Fire", "armor_Vs_Acid", "armor_Vs_Electric", "armor_Vs_Nether"):
            r[a] = 0
        r["b_h"] = bh
        for side in ("l_f", "r_f", "l_b", "r_b"):
            r["h_" + side], r["m_" + side], r["l_" + side] = hi, mid, lo
        parts.append(r)
    w.tables["weenie_properties_body_part"] = parts
    return w


def _set(w, category, quest, actions, style=None, substyle=None):
    es = D.emote_set(w, category, quest)
    es.fields["style"], es.fields["substyle"] = style, substyle
    es.actions = [dict(a, order=i) for i, a in enumerate(actions)]
    w.emotes.append(es)


CHECK_ROW_DELAY = 5.0     # the player check's row


def player_check(d, at, stem, seen_signal, gone_signal, sight=25.0, beats=2, beat_seconds=5.0, events=(),
                 three_times=True):
    """The author's checker and generator (module docstring)."""
    stem = str(stem or "").strip()
    if not stem:
        raise ValueError("Give the player check a name.")
    seen = check_name("signal", seen_signal) if str(seen_signal or "").strip() else f"{camel(stem)}Seen"
    gone = check_name("signal", gone_signal)
    if M.signal_key(seen) == M.signal_key(gone):
        raise ValueError("The signal for a player seen must differ from the one sent when nobody is left.")
    sight, beat_seconds, beats = float(sight), float(beat_seconds), int(beats)
    if sight <= 0:
        raise ValueError("How far the checker sees must be above 0.")
    if beat_seconds <= 0:
        raise ValueError("The heartbeat's seconds must be above 0.")
    if not 1 <= beats < TIMER_MAX:
        raise ValueError(f"The heartbeats with no player are 1 to {TIMER_MAX - 1}.")
    stops = []
    for e in events or ():
        e = check_name("event", e)
        if M.event_key(e) not in {M.event_key(x) for x in stops}:
            stops.append(e)

    chk = _creature(d, stem, CHECKER_INTS + [("HearLocalSignals", 1), ("HearLocalSignalsRadius", CHECK_RADIUS)],
                    CHECKER_BOOLS, CHECKER_FLOATS + [("VisualAwarenessRange", sight)], CHECKER_SKILLS,
                    CHECKER_BODY, False)
    _set(chk, NEW_ENEMY, None, [D.action(0, LOCAL_SIGNAL, message=seen), D.action(1, DELETE_SELF)])
    _set(chk, RECEIVE, gone, [D.action(0, DELETE_SELF)])

    gen = _creature(d, f"{stem} Gen", CHECK_GEN_INTS + [("HearLocalSignals", 1),
                                                        ("HearLocalSignalsRadius", CHECK_RADIUS)],
                    CHECK_GEN_BOOLS, CHECK_GEN_FLOATS + [("HeartbeatInterval", beat_seconds)], CHECK_GEN_SKILLS,
                    [b[0] for b in _BODY], True)
    for n, v in CHECK_STRINGS:
        D.set_prop(gen, D.STRING, _PS[n], v)
    r = D.gen_row(gen.class_id, chk.class_id, 1)
    # the row's delay is the author's: 5 seconds. A destroyed
    # checker frees its row and the next is made no sooner than that
    # (`GeneratorProfile.cs:106-114, 563`: NextAvailable = now + Delay)
    r["max_Create"], r["delay"] = 2, CHECK_ROW_DELAY
    D._refresh_comment(d, r)
    gen.tables[D.GENERATOR] = [r]
    unlock, timer = f"{UNLOCK}@SkipFirst", f"{TIMER}@{beats}-{TIMER_MAX}"
    _set(gen, HEARTBEAT, None, [D.action(0, INQ_MY, message=unlock)], NON_COMBAT, READY)
    _set(gen, QUEST_FAILURE, unlock, [D.action(0, STAMP_MY, message=UNLOCK)])
    _set(gen, QUEST_SUCCESS, unlock, [D.action(0, INQ_MY_SOLVES, message=timer, min=beats, max=TIMER_MAX)])
    _set(gen, QUEST_FAILURE, timer, [D.action(0, STAMP_MY, message=TIMER)])
    sends = [D.action(0, LOCAL_SIGNAL, message=gone, delay=0 if i == 0 else 1)
             for i in range(3 if three_times else 1)]
    _set(gen, QUEST_SUCCESS, timer, [D.action(0, STOP_EVENT, message=e) for e in stops] + sends
         + [D.action(0, DELETE_SELF)])
    _set(gen, RECEIVE, seen, [D.action(0, ERASE_MY, message=TIMER)])

    times = "three times, a second apart," if three_times else "once"
    said = [f"A new checker {d.label(chk.class_id)}: a Creature no player sees (Visibility: only an admin "
            f"in /adminvision) or can attack (Attackable False), that never moves (AiImmobile). Its "
            f"TargetingTactic makes it a monster, so a player within {sight:g} of it (VisualAwarenessRange) "
            f"wakes it - when the player moves, and 0.75 seconds after the checker is made if a player is "
            f"already there. Waking runs its NewEnemy emote: it sends \"{seen}\" and deletes itself. On "
            f"hearing \"{gone}\" it deletes itself too.",
            f"A new generator {d.label(gen.class_id)}: a Creature nobody sees or can attack, as Base ACE's "
            f"own building blocks are. It keeps checkers coming: InitGeneratedObjects 2, MaxGeneratedObjects 3, "
            f"its row 1 at a time and at most 2; it makes the first ones at its first regeneration, and "
            f"when one deletes itself another is made about {CHECK_ROW_DELAY:g} seconds later (the row's "
            f"delay {CHECK_ROW_DELAY:g}; RegenerationInterval 0.5). So while a player is near, \"{seen}\" keeps coming.",
            f"Every heartbeat ({beat_seconds:g} seconds, HeartbeatInterval) it counts one beat with no player "
            f"(StampMyQuest \"{TIMER}\", kept on the generator alone), the first beat skipped "
            f"(\"{UNLOCK}\"); each \"{seen}\" it hears clears the count (EraseMyQuest). When the count "
            f"reaches {beats} (InqMyQuestSolves, at least {beats}) - between {beats} and {beats + 1} "
            f"heartbeats after a player was last seen - it "
            + (f"stops the event{'s' if len(stops) > 1 else ''} {', '.join(chr(34) + e + chr(34) for e in stops)}"
               f" (StopEvent), " if stops else "")
            + f"sends \"{gone}\" {times} and deletes itself; the checkers hear it and go too.",
            f"Sent {times}" + (" because a weenie busy running another emote when a signal comes does not "
                               "hear it." if three_times else ": a weenie busy running another emote when it "
                                                               "comes does not hear it."),
            f"Not counted as a player: one who is not attackable (an admin made so), teleporting or hidden. "
            f"Counted as one: a player's combat pet, and a faction monster. The {sight:g} is multiplied by the "
            f"server's mob_awareness_range setting.",
            f"\"{TIMER}\" and \"{UNLOCK}\" must not be quests in the server's quest table: a quest there of "
            f"either name brings its own timer and solve limit, and the check may never give up.",
            f"Only the checkers hear \"{gone}\" yet: give the rest of the room a clean-up signal for it."]
    said += _attach(d, at, gen)
    return said


# ---- started and stopped by a signal, death, placeholders (module docstring) ----

def start_on_signal(d, at, signal, radius=RADIUS):
    """The generator at `at` makes nothing until it hears `signal`."""
    signal = check_name("signal", signal)
    if not d.editable(at):
        raise ValueError(f"{d.label(at)} is not in this folder, so it cannot be changed here.")
    w = d.weenie(at)
    if not w.rows(D.GENERATOR):
        raise ValueError(f"{d.label(at)} spawns nothing: add what it spawns first.")
    said = []
    mx, init = D.counts_of(w)
    regen = D.get_prop(w, D.FLOAT, _PF["RegenerationInterval"]) or 0
    if init:
        D.set_prop(w, D.INT, M.INIT_GENERATED, 0)
    if regen != 0:
        D.set_prop(w, D.FLOAT, _PF["RegenerationInterval"], 0.0)
    d.full[at] = False
    kept = hear(d, w, radius)
    if D.has_action(w, RECEIVE, signal, GENERATE):
        said.append(f"{d.label(at)} already makes what its rows say on hearing \"{signal}\".")
    else:
        where = D.add_actions(w, RECEIVE, signal, [D.action(0, GENERATE)])
        said.append(f"{d.label(at)}: on hearing \"{signal}\" within "
                    f"{D.get_prop(w, D.INT, M.HEAR_RADIUS)} of it, it makes what its rows say "
                    f"(Generate), never more than its MaxGeneratedObjects ({mx}) at once - {where}.")
    if init or regen:
        said.append(f"It no longer makes anything by itself: InitGeneratedObjects {init} -> 0"
                    + (f", RegenerationInterval {regen:g} -> 0" if regen else "") + ".")
    if kept:
        said.append(kept)
    if D.get_prop(w, D.STRING, M.GENERATOR_EVENT) and D.get_prop(w, D.INT, M.TIME_TYPE) == M.TIME_EVENT:
        said.append("It follows an event: while the event is off it is disabled and does not act on the signal.")
    return said


def stop_on_signal(d, at, signal, radius=RADIUS):
    """The weenie at `at` deletes itself, and what it made, on hearing `signal`."""
    signal = check_name("signal", signal)
    if not d.editable(at):
        raise ValueError(f"{d.label(at)} is not in this folder, so it cannot be changed here.")
    w = d.weenie(at)
    if D.has_action(w, RECEIVE, signal, DELETE_SELF):
        return [f"{d.label(at)} already deletes itself on hearing \"{signal}\"."]
    kept = hear(d, w, radius)
    where = D.add_actions(w, RECEIVE, signal, [D.action(0, DELETE_SELF)])
    line = (f"{d.label(at)}: on hearing \"{signal}\" it deletes itself (DeleteSelf: no death, no "
            f"corpse, no loot)")
    if w.rows(D.GENERATOR):
        kind = D.get_prop(w, D.INT, DESTROY_TYPE)
        if not kind:
            D.set_prop(w, D.INT, DESTROY_TYPE, DESTRUCT["Destroy"])
            line += (", and everything it made that is still alive goes with it "
                     "(GeneratorDestructionType Destroy; corpses stay)")
        else:
            line += f"; what it made follows its own GeneratorDestructionType ({kind})"
    said = [f"{line} - {where}."]
    if kept:
        said.append(kept)
    said.append("No emote stops a generator in place: a generator above it makes a fresh one at its "
                "next regeneration.")
    return said


def death_signal(d, wcid):
    """The signal a weenie's death is given by default: <NameInCamelCase>Dead."""
    return f"{camel(d.name_of(wcid)) or wcid}Dead"


def on_death_spawn(d, at, signal="", name="", spawns=(), radius=RADIUS, host=None):
    """When the creature at `at` dies it sends a signal, and a new signal
    generator that hears it makes `spawns`. The new generator is spawned by
    `host`, the nearest generator above the creature (module docstring)."""
    if not d.editable(at):
        raise ValueError(f"{d.label(at)} is not in this folder, so it cannot be given a Death emote.")
    kw = d.weenie(at)
    if kw.type not in CREATURE_TYPES:
        raise ValueError(f"{d.label(at)} is not a Creature: only a creature dies.")
    sig = check_name("signal", signal) if str(signal or "").strip() else death_signal(d, at)
    said = []
    if D.has_action(kw, DEATH, None, LOCAL_SIGNAL, sig):
        said.append(f"{d.label(at)} already sends \"{sig}\" on death.")
    else:
        where = D.add_actions(kw, DEATH, None, [D.action(0, LOCAL_SIGNAL, message=sig)])
        said.append(f"{d.label(at)}: on death it sends \"{sig}\" (LocalSignal) - {where}.")
    gen_name = str(name or "").strip() or f"{kw.name} Death Gen"
    said += signal_generator(d, host, gen_name, sig, "", spawns, radius)
    said.append(f"The new generator stands where the generator that makes it stands, and hears only "
                f"within {int(radius)} of itself: {d.label(at)} must die that close to it.")
    return said


# ACE-World's 35186 Hulking Rabbit Pelt, property by ACE name (EncumbranceVal lowered)
STUB_ITEM_INTS = [("ItemType", ENUMS["ItemType"]["Misc"]), ("EncumbranceVal", 5),
                  ("ItemUseable", ENUMS["Usable"]["No"]),
                  ("PhysicsState", ENUMS["PhysicsState"]["Ethereal"] | ENUMS["PhysicsState"]["IgnoreCollisions"]
                   | ENUMS["PhysicsState"]["Gravity"])]
STUB_ITEM_BOOLS = [("Inscribable", True)]
STUB_ITEM_DIDS = [("Setup", 0x020006F2), ("SoundTable", 0x20000014), ("Icon", 0x06001B3B),
                  ("PhysicsEffectTable", 0x3400002B)]
# a plain creature's physics (ACE-World's 7 Drudge Skulker) on the Stopgap's human
STUB_CREATURE_INTS = [("ItemType", ENUMS["ItemType"]["Creature"]), ("CreatureType", 31),
                      ("ItemsCapacity", -1), ("ContainersCapacity", -1),
                      ("ItemUseable", ENUMS["Usable"]["No"]), ("Level", 1),
                      ("PhysicsState", ENUMS["PhysicsState"]["ReportCollisions"]
                       | ENUMS["PhysicsState"]["Gravity"])]
STUB_CREATURE_BOOLS = [("Stuck", True), ("IgnoreCollisions", False), ("ReportCollisions", True),
                       ("Ethereal", False), ("GravityStatus", True), ("Attackable", False)]
STUB_KINDS = ("creature", "item")
PLACEHOLDER = "Placeholder"           # its Template: the Project panel counts it in the band of what it stands for
# a new placeholder's number: the project's Placeholders band where it has one, else the band of what it
# stands in for (`Projects.next_free` with a list of kinds); its file goes in the project's
# Weenies/Placeholders folder (`Draft.path_of`, `core/projectfolders.py`)


def placeholder(d, at, name, kind="creature", count=1, attackable=False):
    """A stub weenie under `name`, spawned by `at`: a real, loadable weenie that
    expects to be saved over (module docstring). `attackable`: a Scripted fight's wave or boss creature, which
    can be killed (Attackable True); any other placeholder cannot."""
    if kind not in STUB_KINDS:
        raise ValueError("A placeholder is a creature or an item.")
    name = str(name or "").strip()
    if not name:
        raise ValueError("Give the placeholder the name the real weenie will have.")
    if kind == "creature":
        bools = [(k, True) if k == "Attackable" and attackable else (k, v) for k, v in STUB_CREATURE_BOOLS]
        w = _creature(d, name, STUB_CREATURE_INTS, bools,
                      _BOTH_FLOATS + [("HeartbeatInterval", 5)], CHECK_GEN_SKILLS, [b[0] for b in _BODY], True,
                      kind=(PLACEHOLDERS, CREATURES), label=PLACEHOLDER)
        what = ("a human at level 1 that can be attacked (Attackable True), so the fight can be played through"
                if attackable else "a human at level 1 that cannot be attacked (Attackable False), so a stand-in "
                "cannot be killed and trip a deaths counter")
    else:
        w = d.new_weenie(name, GENERIC, kind=(PLACEHOLDERS, ITEMS), label=PLACEHOLDER)
        for table, owner, values in ((D.INT, _PI, STUB_ITEM_INTS), (D.BOOL, _PB, STUB_ITEM_BOOLS),
                                     (D.DID, _PD, STUB_ITEM_DIDS)):
            for n, v in values:
                D.set_prop(w, table, owner[n], v)
        what = "an item that can be picked up, looking like Base ACE's Hulking Rabbit Pelt"
    d.stubs[w.class_id] = kind
    said = [f"A placeholder {d.label(w.class_id)}: {what}. It is a real weenie the server loads, "
            f"written to {d.path_of(w.class_id)} with the rest of the draft; open it in a weenie "
            f"tab and save the real {kind} over it, and it stops being a placeholder."]
    if at is not None:
        said += D.add_spawn(d, at, w.class_id, int(count))
    return said


# ---- the canvas's steps: a child under a box, and the small signal templates ------

SPAWN, DROP = "spawn", "drop"
CREATURE_REGEN = 60.0


def controller(d, name):
    """A new Creature to count deaths with: the player check's generator's
    weenie (ACE-World's Stopgap controller's values) with no rows and no emotes."""
    return _creature(d, name, _BOTH_INTS + [("CreatureType", 31), ("Mass", 120), ("Level", 15),
                                            ("ShowableOnRadar", 0), ("PlayerKillerStatus", 16)],
                     CHECK_GEN_BOOLS, _BOTH_FLOATS + [("HeartbeatInterval", 5)], CHECK_GEN_SKILLS,
                     [b[0] for b in _BODY], True)


def creature_spawns(d, at, child, count=1):
    """The creature at `at` spawns `child` while it lives (module docstring)."""
    said = D.add_spawn(d, at, child, count)
    w = d.weenie(at)
    if not (D.get_prop(w, D.FLOAT, _PF["RegenerationInterval"]) or 0) > 0:
        D.set_prop(w, D.FLOAT, _PF["RegenerationInterval"], CREATURE_REGEN)
        said.append(f"{d.label(at)} had no RegenerationInterval, and a creature makes its rows only at "
                    f"a regeneration: it is given {CREATURE_REGEN:g} seconds.")
    regen = D.get_prop(w, D.FLOAT, _PF["RegenerationInterval"])
    said.append(f"A creature makes what it spawns as soon as it is in the world and tops it up every "
                f"{regen:g} seconds while it lives; what it made stays when it dies, unless it has a "
                f"GeneratorDestructionType.")
    return said


def creature_regen(d, at, every=CREATURE_REGEN):
    """A creature that has rows and no RegenerationInterval makes none of them by itself
    (`wiring.creature_waits`; module docstring, "A creature that spawns"): give it what
    `creature_spawns` gives one, an interval of `every` seconds. One step, one Undo."""
    w = _own(d, at)
    if w.type not in CREATURE_TYPES:
        raise ValueError(f"{d.label(at)} is not a Creature: this is for a creature that spawns.")
    have = D.get_prop(w, D.FLOAT, _PF["RegenerationInterval"]) or 0
    if have > 0:
        return [f"{d.label(at)} already makes what it spawns by itself, every {have:g} seconds."]
    D.set_prop(w, D.FLOAT, _PF["RegenerationInterval"], float(every))
    return [f"{d.label(at)} now makes what it spawns as soon as it is in the world and tops it up every "
            f"{float(every):g} seconds while it lives (RegenerationInterval {float(every):g})."]


def _weenie_or_stub(d, wcid, name, kind, attackable=False):
    """The weenie picked, or a placeholder made now under the name given."""
    if wcid is not None:
        return [], int(wcid)
    before = set(d.new)
    said = placeholder(d, None, name, kind, attackable=attackable)
    return said, next(iter(set(d.new) - before))


def death_spawn(d, at, wcid=None, name="", kind="creature", count=1, signal="", host=None):
    """When the creature at `at` dies, the weenie picked (or a placeholder) is
    made by a new signal generator (`on_death_spawn`)."""
    _creature_at(d, at)
    said, wcid = _weenie_or_stub(d, wcid, name, kind)
    return said + on_death_spawn(d, at, signal, "", [(wcid, int(count))], RADIUS, host)


def hear_start_event(d, at, signal, event, radius=RADIUS):
    return hear_event(d, at, signal, event, True, radius)


def hear_stop_event(d, at, signal, event, radius=RADIUS):
    return hear_event(d, at, signal, event, False, radius)


def wave_generator(d, at):
    """Whether `at` is a wave's generator, or a wave's further group's (`waves`' roles "wave N", "group N B")."""
    rec = d.made_by.get(at) if at is not None else None
    parts = str(rec.get("role") or "").split() if isinstance(rec, dict) else []
    return (len(parts) == 2 and parts[0] == "wave" and parts[1].isdigit()) or (
        len(parts) == 3 and parts[0] == "group" and parts[1].isdigit())


def boss_generator(d, at):
    """Whether `at` is a fight's boss generator: a signal generator (the "signal" template's record in `Draft.made_by`)
    hearing the signal a waves holder sends when its last wave is dead - the test `fightsteps.work_out` names the
    "Boss" step by, so the form's boss generator and one made by hand on the boxes are the same."""
    rec = d.made_by.get(at) if at is not None else None
    if not isinstance(rec, dict) or rec.get("template") != "signal":
        return False
    heard = M.signal_key(str((rec.get("values") or {}).get("signal") or ""))
    return bool(heard) and any(
        isinstance(r, dict) and r.get("role") == "holder" and heard == M.signal_key(
            str((r.get("values") or {}).get("finished_signal") or ""))
        for r in d.made_by.values())


def add_child(d, at, how=SPAWN, wcid=None, name="", kind="creature", count=1, chance=1.0, close=False,
              attackable=False):
    """One "+ Add" of a creature or an item: the weenie `wcid`, or a placeholder
    named `name` when it is None; under `at` as a spawn row or as a drop on
    death; with no `at`, it is where a new tree starts. `attackable`: its placeholder Attackable (`placeholder`);
    one under a wave's generator or a fight's boss generator always is (`wave_generator`, `boss_generator`),
    so a wave or boss built by hand on the boxes writes what the form writes."""
    attackable = attackable or wave_generator(d, at) or boss_generator(d, at)
    said, wcid = _weenie_or_stub(d, wcid, name, kind, attackable)
    if at is None:
        d.start = wcid
        return said
    if how == DROP:
        return said + D.add_drop(d, at, wcid, chance, count, close)
    if how != SPAWN:
        raise ValueError("A weenie comes from the box above as a spawn or as a drop on death.")
    if d.peek(at).type in CREATURE_TYPES:
        return said + creature_spawns(d, at, wcid, count)
    return said + D.add_spawn(d, at, wcid, count)


def _own(d, at):
    if not d.editable(at):
        raise ValueError(f"{d.label(at)} is not in this folder, so it cannot be changed here.")
    return d.weenie(at)


def _hears(d, at, signal, radius, act, words, etype):
    """Add one action to what `at` does on hearing `signal`."""
    signal = check_name("signal", signal)
    w = _own(d, at)
    kept = hear(d, w, radius)
    where = D.add_actions(w, RECEIVE, signal, [act])
    return [f"{d.label(at)}: on hearing \"{signal}\" within {D.get_prop(w, D.INT, M.HEAR_RADIUS)} of "
            f"it, {words} ({etype}) - {where}."] + ([kept] if kept else [])


def hear_pass_on(d, at, signal, send, radius=RADIUS):
    send = check_name("signal", send)
    if M.signal_key(send) == M.signal_key(check_name("signal", signal)):
        raise ValueError("The signal passed on must differ from the one heard.")
    return _hears(d, at, signal, radius, D.action(0, LOCAL_SIGNAL, message=send),
                  f"it sends \"{send}\"", "LocalSignal")


def _text(text):
    text = str(text or "").strip()
    if not text:
        raise ValueError("Type what it says.")
    return text


def hear_say(d, at, signal, text, radius=RADIUS, show=False):
    """`show`: a weenie hidden with Visibility is drawn tiny instead (`unseen.after_line`;
    the builder's own always is), so players see the line."""
    text = _text(text)
    said = _hears(d, at, signal, radius, D.action(0, LOCAL_BROADCAST, message=text),
                  f"players who can see it are told \"{text}\"", "LocalBroadcast")
    return said + U.after_line(d, at, d.weenie(at), show)


def script_id(script):
    """A PlayScript's number, by ACE's name for it."""
    if PLAY_SCRIPTS.get(script):
        return PLAY_SCRIPTS[script]
    raise ValueError(f"\"{script}\" is not one of ACE's PlayScript effects.")


def hear_effect(d, at, signal, script, radius=RADIUS):
    sid = script_id(script)
    return _hears(d, at, signal, radius, D.action(0, PHYS_SCRIPT, p_Script=sid),
                  f"it plays the effect {script} on itself", f"PhysScript {sid}")


def hear_event(d, at, signal, event, start=True, radius=RADIUS):
    event = check_name("event", event)
    return _hears(d, at, signal, radius, D.action(0, START_EVENT if start else STOP_EVENT, message=event),
                  f"it {'starts' if start else 'stops'} the event \"{event}\"",
                  "StartEvent" if start else "StopEvent")


def hear_open(d, at, signal, radius=RADIUS):
    if _own(d, at).type != DOOR:
        raise ValueError(f"{d.label(at)} is not a Door: only a door opens itself.")
    return _hears(d, at, signal, radius, D.action(0, OPEN_ME),
                  "it opens, and stays open until something closes it", "OpenMe")


def _creature_at(d, at):
    w = _own(d, at)
    if w.type not in CREATURE_TYPES:
        raise ValueError(f"{d.label(at)} is not a Creature: only a creature dies.")
    return w


def _dies(d, at, act, words, etype):
    w = _creature_at(d, at)
    where = D.add_actions(w, DEATH, None, [act])
    return [f"{d.label(at)}: on death {words} ({etype}) - {where}."]


def death_send(d, at, signal=""):
    """The creature sends a signal as it dies: the name given, else <Name>Dead."""
    w = _creature_at(d, at)
    sig = check_name("signal", signal) if str(signal or "").strip() else death_signal(d, at)
    if D.has_action(w, DEATH, None, LOCAL_SIGNAL, sig):
        return [f"{d.label(at)} already sends \"{sig}\" on death."]
    return _dies(d, at, D.action(0, LOCAL_SIGNAL, message=sig), f"it sends \"{sig}\"", "LocalSignal")


def death_say(d, at, text, show=False):
    text = _text(text)
    said = _dies(d, at, D.action(0, LOCAL_BROADCAST, message=text),
                 f"players who can see it are told \"{text}\"", "LocalBroadcast")
    return said + U.after_line(d, at, d.weenie(at), show)


def death_stop_event(d, at, event):
    event = check_name("event", event)
    return _dies(d, at, D.action(0, STOP_EVENT, message=event), f"it stops the event \"{event}\"", "StopEvent")


def death_generate(d, at):
    if not _creature_at(d, at).rows(D.GENERATOR):
        raise ValueError(f"{d.label(at)} spawns nothing: add what it spawns first.")
    return _dies(d, at, D.action(0, GENERATE), "it makes one more pass over its own spawn rows, never "
                 "more than its MaxGeneratedObjects alive at once", "Generate")


def death_activate(d, at):
    return _dies(d, at, D.action(0, ACTIVATE),
                 "it activates what it is linked to: the door, switch or pressure plate its landblock "
                 "instance is linked under (a door opens if it is not locked); with no link, the "
                 "generator that made it, which makes its rows again if its ActivationResponse has "
                 "Generate", "Activate")


def _ticked(nodes):
    nodes = list(dict.fromkeys(int(n) for n in nodes or ()))
    if not nodes:
        raise ValueError("No box is ticked.")
    return nodes


def delete_these(d, at, signal, nodes, radius=RADIUS):
    """Every box ticked deletes itself on hearing `signal`."""
    signal = check_name("signal", signal)
    said = []
    for n in _ticked(nodes):
        said += [s for s in stop_on_signal(d, n, signal, radius) if not s.startswith("No emote stops")]
    return said


def start_these(d, at, signal, nodes, radius=RADIUS):
    """Every generator ticked makes its rows on hearing `signal`, and nothing until then."""
    signal = check_name("signal", signal)
    said = []
    for n in _ticked(nodes):
        said += start_on_signal(d, n, signal, radius)
    return said


def death_delete(d, at, nodes, signal="", radius=RADIUS):
    said = death_send(d, at, signal)
    sig = signal if str(signal or "").strip() else death_signal(d, at)
    return said + delete_these(d, at, sig, nodes, radius) + [
        f"Each hears only within {int(radius)} of itself: {d.label(at)} must die that close."]


def death_start(d, at, nodes, signal="", radius=RADIUS):
    said = death_send(d, at, signal)
    sig = signal if str(signal or "").strip() else death_signal(d, at)
    return said + start_these(d, at, sig, nodes, radius) + [
        f"Each hears only within {int(radius)} of itself: {d.label(at)} must die that close."]


def count_deaths(d, at, done_signal, children=None, name="Death Counter", reset_signal="", radius=RADIUS):
    """"When these die, send…": a new controller under `at` that counts the
    deaths of `children` (`wait_for_deaths` on a controller made here).
    `children` None - not asked, as for a node of a saved encounter given this
    template in a list - makes the controller counting nothing yet, its signals
    checked now; its creatures are ticked later (`count_these`). An empty
    list - asked, and nothing ticked - is refused."""
    name = str(name or "").strip()
    if not name:
        raise ValueError("Give the building block a name.")
    if children is None:
        check_name("signal", done_signal)
        if str(reset_signal or "").strip() and M.signal_key(check_name("signal", reset_signal)) == \
                M.signal_key(done_signal):
            raise ValueError("The signal that forgets the deaths must differ from the one sent when all have died.")
        kids = None
    else:
        kids = _ticked(children)
    w = controller(d, name)
    said = [f"A new building block {d.label(w.class_id)}: a Creature nobody sees or can attack, as "
            f"Base ACE's own building blocks are."]
    if at is not None:
        said += D.add_spawn(d, at, w.class_id, 1)
    if kids is None:
        return said + [f"{d.label(w.class_id)} counts nothing yet: on the Scripted fight tab, its box's Signal menu, "
                       f"\"{COUNT_THESE}\", ticks the creatures whose deaths it counts."]
    return said + wait_for_deaths(d, at, kids, done_signal, w.class_id, "", radius, reset_signal)


def _order(a):
    return a.get("order") or 0


NOT_COUNTER_SHAPE = ("its emotes are not in the shape \"Counts deaths\" writes (a ReceiveLocalSignal set "
                     "a creature that stamps a mark and asks after the first, and a QuestSuccess chain "
                     "that sends one signal), so which creatures it counts cannot be read back")


@dataclass
class Counting:
    """A deaths counter read back (`counter_reading`)."""
    wcid: int
    children: list                  # the creatures it counts, in the order its sets are written
    signals: dict                   # WCID -> the signal that creature sends on death
    done: str                       # the signal it sends when all have died
    reset: str = ""                 # the signal that makes it forget, or ""
    radius: int = RADIUS
    sets: list = field(default_factory=list)    # its own emote sets that are the counting
    once: str = ""                  # "Once…": the signal it sends to remove its generators, or "" (`set_deaths`)


def counter_reading(d, wcid):
    """(Counting, "") for a deaths counter whose creatures can be read back,
    (None, why) for a weenie that has a counter's marks but whose creatures
    cannot be read back, and (None, "") for anything that is not a deaths
    counter.

    A counter "Counts deaths" made and counting nothing is read from the
    draft's record (`Draft.made_by`, kept per project in `encounter
    nodes.json`); any other from its own emotes, as `wait_for_deaths` writes
    them, so one read from the folder with no record is read too: each
    ReceiveLocalSignal set that stamps a mark (StampMyQuest, then
    InqMyQuestSolves of the first mark) names a signal, the one creature that
    sends that signal in a Death set is counted, the QuestSuccess set that
    sends a LocalSignal names the signal sent when all have died, and a
    ReceiveLocalSignal set of EraseMyQuest alone names the one that makes it
    forget. Senders are looked for in the folder with the draft laid over it
    (`Draft.applied`)."""
    if wcid is None:
        return None, ""
    try:
        w = d.peek(int(wcid))
    except (ValueError, OSError, KeyError):
        return None, ""
    rec = d.made_by.get(int(wcid))
    rec = rec if rec and rec.get("template") == "count_deaths" else None
    v = (rec or {}).get("values") or {}
    stamps = [es for es in w.emotes if es.fields.get("category") == RECEIVE
              and any(a.get("type") == STAMP_MY for a in es.actions)]
    if not stamps:
        if rec is None or not v.get("done_signal"):
            return None, ""
        return Counting(int(wcid), [], {}, v.get("done_signal"), v.get("reset_signal") or "",
                        int(v.get("radius") or RADIUS)), ""
    if w.type not in CREATURE_TYPES:
        return None, "it is not a Creature, and only a Creature keeps the marks it counts with"
    marks, first, sets = {}, None, list(stamps)
    for es in stamps:
        acts = sorted(es.actions, key=_order)
        if (len(acts) != 2 or acts[0].get("type") != STAMP_MY or acts[1].get("type") != INQ_MY_SOLVES
                or not es.fields.get("quest")):
            return None, NOT_COUNTER_SHAPE
        first = first or acts[1].get("message")
        if M.signal_key(acts[1].get("message") or "") != M.signal_key(first or ""):
            return None, NOT_COUNTER_SHAPE
        marks[es.fields["quest"]] = acts[0].get("message") or ""
    keys = {M.signal_key(m) for m in marks.values()}
    done, once = None, ""
    for es in w.emotes:
        if es.fields.get("category") != QUEST_SUCCESS or M.signal_key(es.fields.get("quest") or "") not in keys:
            continue
        acts = sorted(es.actions, key=_order)
        tail = _once_tail(acts)
        if tail:
            if once:
                return None, NOT_COUNTER_SHAPE
            once, acts = tail, acts[:-2]
        for a in acts:
            if a.get("type") not in (INQ_MY_SOLVES, LOCAL_SIGNAL, ERASE_MY):
                return None, NOT_COUNTER_SHAPE
            if a.get("type") == LOCAL_SIGNAL:
                if done is not None:
                    return None, NOT_COUNTER_SHAPE
                done = a.get("message")
        if tail and not any(a.get("type") == LOCAL_SIGNAL for a in acts):
            return None, NOT_COUNTER_SHAPE
        sets.append(es)
    if not done:
        return None, NOT_COUNTER_SHAPE
    reset = ""
    for es in w.emotes:
        if (es.fields.get("category") == RECEIVE and es not in stamps and es.actions
                and all(a.get("type") == ERASE_MY and M.signal_key(a.get("message") or "") in keys
                        for a in es.actions)):
            if reset:
                return None, NOT_COUNTER_SHAPE
            reset = es.fields.get("quest") or ""
            sets.append(es)
    enc = d.applied()
    children, signals = [], {}
    for sig in marks:
        s = enc.signals.get(M.signal_key(sig))
        who = list(dict.fromkeys(u.wcid for u in (s.senders if s else ()) if u.category == DEATH))
        if not who:
            return None, f"no creature in the folder sends \"{sig}\" on death, so what it counts cannot be read back"
        if len(who) > 1:
            return None, (f"{len(who)} creatures send \"{sig}\" on death and it counts them as one death, "
                          f"which ticking boxes cannot show")
        children.append(who[0])
        signals[who[0]] = sig
    return Counting(int(wcid), children, signals, done, reset, int(v.get("radius") or RADIUS), sets, once), ""


def counted(d, wcid):
    """The creatures the deaths counter counts now ([] when it counts none, or
    cannot be read back)."""
    c, _why = counter_reading(d, wcid)
    return list(c.children) if c is not None else []


def counts_nothing(d, wcid):
    """Whether this weenie is a deaths counter "Counts deaths" made (the
    draft's record, `Draft.made_by`) that counts no death yet: no
    ReceiveLocalSignal set of it stamps a mark (`wait_for_deaths`)."""
    rec = d.made_by.get(wcid) if wcid is not None else None
    if not rec or rec.get("template") != "count_deaths":
        return False
    try:
        w = d.peek(wcid)
    except (ValueError, OSError, KeyError):
        return False
    return not any(es.fields.get("category") == RECEIVE and any(a.get("type") == STAMP_MY for a in es.actions)
                   for es in w.emotes)


COUNT_THESE = "Choose the creatures it counts…"
CHANGE_THESE = "Change the creatures it counts…"


def _hears_elsewhere(enc, sig, but):
    s = enc.signals.get(M.signal_key(sig))
    return [u.wcid for u in (s.hearers if s else ()) if u.wcid != but]


def count_these(d, at, children, keep=()):
    """"Choose the creatures it counts…" / "Change the creatures it counts…":
    the deaths counter at `at` counts exactly the creatures ticked, with
    `keep` - those it counts that the page has no box for, so could not
    offer to untick.

    Its counting (`Counting.sets`) is taken out and written again for the new
    set by `wait_for_deaths`, with the signal it sends and the one that makes
    it forget as they were. A creature newly counted is given its death
    signal (a LocalSignal in every Death set, as any death signal, and the
    Problems page warns where a roll can run none). A creature no longer
    counted has that one LocalSignal taken out of its Death sets and nothing
    else, and keeps it where another weenie still hears the signal. Ticking
    none leaves it counting nothing, kept as a "Counts deaths" record so it
    can be given creatures again."""
    if at is None:
        raise ValueError("Pick a deaths counter first.")
    at = int(at)
    if not d.editable(at):
        raise ValueError(f"{d.label(at)} is not in this folder, so it cannot be changed here.")
    w = d.weenie(at)                    # first, so the sets read back are this weenie's own
    c, why = counter_reading(d, at)
    if c is None:
        raise ValueError(f"{d.label(at)}: {why}." if why else
                         f"{d.label(at)} is not a deaths counter whose creatures can be changed here.")
    kids = list(dict.fromkeys([int(n) for n in children or ()] + [int(n) for n in keep or ()]))
    if at in kids:
        raise ValueError(f"{d.label(at)} cannot count its own death.")
    new_sigs = death_signals(d, kids)
    enc = d.applied()
    said = []
    if c.once:                          # "Once…" is written again below, for the creatures now counted
        _once_off(d, at, c.once)
    if c.sets:
        ids = {id(es) for es in c.sets}
        w.emotes = [es for es in w.emotes if id(es) not in ids]
    for kid, sig in c.signals.items():
        if kid in new_sigs and M.signal_key(new_sigs[kid]) == M.signal_key(sig):
            continue
        others = _hears_elsewhere(enc, sig, at)
        if others:
            said.append(f"{d.label(kid)} keeps sending \"{sig}\" on death: {d.label(others[0])} also hears it.")
            continue
        kw = d.weenie(kid)
        taken = 0
        for es in list(D.sets_for(kw, DEATH)):
            hit = [a for a in es.actions if a.get("type") == LOCAL_SIGNAL
                   and M.signal_key(a.get("message") or "") == M.signal_key(sig)]
            for a in hit:
                es.actions.remove(a)
                taken += 1
            for i, a in enumerate(sorted(es.actions, key=_order)):
                a["order"] = i
            if hit and not es.actions:
                kw.emotes.remove(es)
        if taken:
            said.append(f"{d.label(kid)} is no longer counted: it no longer sends \"{sig}\" on death, "
                        f"and nothing else of it is changed.")
    rec = copy.deepcopy(d.made_by.get(at)) or {"template": "count_deaths", "role": "count_deaths",
                                               "group": at, "values": {}}
    v = rec.setdefault("values", {})
    v.update({"done_signal": c.done, "reset_signal": c.reset, "radius": c.radius})
    if kids:
        said += wait_for_deaths(d, None, kids, c.done, at, "", c.radius, c.reset)
    else:
        said.append(f"{d.label(at)} counts nothing now, so it never sends \"{c.done}\" until it is given "
                    f"creatures again (Signal, \"{COUNT_THESE}\").")
    v["children"] = list(kids)
    d.made_by[at] = rec
    if kids and c.once:
        d._applied = None               # the reading laid over the draft, made again with the new senders
        gens, no = once_plan(d, at)
        if no:
            raise ValueError(no)
        said += _once_on(d, at, c.done, "", gens)
    return said


DEATHS_LABEL = "Deaths to wait for"
# the first form's one sentence: the number is asked on the next step
COUNT_BLURB = "After Add, tick the creatures to count; the next step asks how many deaths of each."
# what a deaths counter is, in plain words: where it is added, on its flag's form and on the
# "Deaths to wait for" form, the whole on hover (`COUNTER_DETAIL`)
COUNTER_HOW = ("This makes a new building block: an unseen creature that the box you add it to makes, on that box's "
               "own spot. It counts the deaths of the creatures you tick (the ones under that box are ticked "
               "already). When enough have died, it sends the signal you name.")
COUNTER_DETAIL = (
    "What is made: a new weenie of this project, a Creature no player sees or can attack. The box you added it "
    "to makes it, standing on that box's own spot (a spawn row with no offset, GeneratorProfile.cs:320-345).\n"
    "What it is pointed at: the creature boxes you tick, not the generator. Each one ticked is given a line in its "
    "Death emotes that sends a signal as it dies (<Name>Dead); the counter hears those and adds one for each death.\n"
    "How many: as many deaths of each as its rows make, unless you change it (the next step, or Open weenie ▸ "
    "Deaths to wait for…).\n"
    "What it sends: the signal you name, once every count is reached; then it counts from 0 again, or with "
    "\"Once\" it removes the generators and itself.\n"
    "For a death to count: the creature must be this project's own (a Base ACE one is copied first, since its "
    "Death emotes change); it must die on the same landblock as the counter and within 70 of it (its "
    "HearLocalSignalsRadius); the counter must still be there (the count is in its memory, lost if it is "
    "deleted or its landblock unloads).")
DEATHS_MENU = "Deaths to wait for…"
# what a deaths counter does after it sends: count again, as it always has, or once, its generators then removed
AFTER_KEY = "after"
AFTER_LABEL = "After sending"
AGAIN = "Count again"
ONCE = "Once, then remove the generator"
ONCE_NOTE = "Once: creatures still alive stay, and the generator comes back when its landblock loads again."


def _deaths_key(kid):
    return f"deaths {int(kid)}"


def _near(enc, at):
    """The spawn tree a deaths counter's numbers are read in: its own, or the
    whole folder when it is in none (as the Problems page reads it)."""
    return M.tree_of(enc, at) if at is not None else None


def deaths_now(d, at):
    """[(creature WCID, deaths waited for)] of the deaths counter at `at`, in
    the order its sets are written: each read from its InqMyQuestSolves'
    `min` (`model.counter_counts`), so a counter written before the number
    could be chosen reads as the number it was written with."""
    c = M.counter_counts(d.applied(), int(at))
    out = []
    for _heard, kids, n in (c[1] if c else ()):
        for kid in kids:
            out.append((kid, max(int(n), 1) if n is not None else 1))
    return out


def deaths_params(d, at):
    """The "Deaths to wait for" boxes of a deaths counter, one a creature it
    counts, each starting at the number it waits for now."""
    enc = d.applied()
    near = _near(enc, at)
    out = []
    for kid, n in deaths_now(d, at):
        made, again, gens = M.ever_made(enc, kid, near)
        name = enc.part(kid).name if enc.part(kid) is not None else str(kid)
        how = (f"its rows make {made}" + (" and make them again after a death" if again else
                                         ", and never again") if gens else "no generator row here makes it")
        start = _start_short(enc, kid, near)
        if start is not None:
            how += f" - only {start} as {'it starts' if len(gens) == 1 else 'they start'} (InitGeneratedObjects)"
        out.append(Param(_deaths_key(kid), f"{DEATHS_LABEL}: {name}", "count", n,
                         f"How many deaths of {name} the counter waits for before it sends its signal: "
                         f"{how}. 1 or more."))
    if out:
        out.append(Param(AFTER_KEY, AFTER_LABEL, "radio", once_now(d, at),
                         f"{AGAIN}: it sets its counts back to 0 (EraseMyQuest) and sends again after as many "
                         f"more deaths. {ONCE}: the generators that make what it counts, and then the counter, "
                         f"delete themselves (DeleteSelf), so nothing more is made and it never sends again.",
                         (AGAIN, ONCE), ONCE_NOTE))
    return out


def _start_short(enc, kid, near):
    """How many of `kid` its generators make as they start, where that is fewer than
    their rows hold when full and nothing makes more (`wiring.made_at_start`); else None.
    The counter's number stays his to choose: the form says this one beside it."""
    got = W.made_at_start(enc, [kid], near)
    if got is None or not got[2]:
        return None
    return got[0]


def _deaths_said(enc, kid, n, near, once=False):
    """One creature's number in plain words, or ValueError: below 1, or more
    than its generators can ever make (`model.never_reached`). `once`: the
    counter sends once and its generators are then removed (`set_deaths`)."""
    part = enc.part(kid)
    name = part.name if part is not None else str(kid)
    if int(n) < 1:
        raise ValueError(f"{name}: {DEATHS_LABEL.lower()} is 1 or more.")
    no = M.never_reached(enc, [kid], int(n), near)
    if no:
        raise ValueError(no)
    made, again, gens = M.ever_made(enc, kid, near)
    deaths = f"{n} {'death' if n == 1 else 'deaths'} of {name}"
    if not gens:
        return f"After {deaths}: no generator row here makes it, so its deaths are counted however it comes."
    start = _start_short(enc, kid, near)
    if start is not None:
        them = "this generator makes" if len(gens) == 1 else "its generators make"
        if n == start:
            return f"It counts the {start} {M._plural(name, start)} {them} as it starts."
        if n > start:
            return (f"Careful: {them} only {start} as {'it starts' if len(gens) == 1 else 'they start'} "
                    f"(InitGeneratedObjects) and never the rest, so {deaths} never come; choose {start} to "
                    f"count those.")
    if n == made:
        return f"It counts every {name} {'this generator makes' if len(gens) == 1 else 'its generators make'}."
    if n < made:
        if once:
            return f"After {deaths}, though its rows make {made}: those still alive then stay."
        return (f"After {deaths}, though its rows make {made}: the next death starts a new count, so it sends "
                f"again after {n} more.")
    return (f"After {deaths}: its rows keep {made} alive at once and make them again after a death, so some of "
            f"the {n} are ones made again.")


def deaths_explain(d, at, values):
    """(sentence, tooltip) for the "Deaths to wait for" form as it stands: what
    will be written, in plain words; ValueError for a number refused."""
    enc = d.applied()
    near = _near(enc, at)
    c = M.counter_counts(enc, int(at))
    done = (c[0] if c else None) or "its signal"
    once = str(values.get(AFTER_KEY, once_now(d, at))) == ONCE
    said = [_deaths_said(enc, kid, int(values.get(_deaths_key(kid), n)), near, once)
            for kid, n in deaths_now(d, at)]
    tip = ("Each number is the InqMyQuestSolves min of that creature's mark: the check passes at that many "
           "stamps or more (QuestManager.cs:507-522).")
    if not once:
        head = f"It sends \"{done}\" once, when every number is reached, then counts from 0 again."
        return " ".join([head] + said), tip
    gens, no = once_plan(d, at)
    if no:
        raise ValueError(no)
    head = (f"It sends \"{done}\" once, when every number is reached, then {_names_of(d, gens)} and the counter "
            f"delete themselves (DeleteSelf), so no more are made and it never sends again.")
    return " ".join([head] + said + _once_more(d, at, gens)), (
        tip + " Once: it then sends a second signal of its own that only the generators hear, and deletes "
              "itself; a creature still alive stays, and all of it is made again when its landblock loads "
              "again (Landblock.cs:204-245).")


def set_deaths(d, at, deaths):
    """The deaths counter at `at` waits for `deaths` ({creature WCID, or its
    form key "deaths <WCID>": how many}) of each creature named: the `min` of
    every InqMyQuestSolves that asks about that creature's mark is set, and
    nothing else of the weenie is changed, so its file changes in those
    numbers alone. Refused below 1 and above what its generators can ever make
    (`model.never_reached`).

    Read in ACE (fork aadedb3, `Source/ACE.Server/`): InqMyQuestSolves runs
    QuestSuccess when the mark's count is at least `min` and at most `max`, an
    unset `max` no limit (`Managers/QuestManager.cs:507-522`,
    `WorldObjects/Managers/EmoteManager.cs:666-677`); a stamp adds one
    (`QuestManager.cs:172-215`). The whole chain, from the death signal heard
    to the EraseMyQuest of every mark, has no delay, so it runs at once,
    action after action (`EmoteManager.cs:1623-1639, 1663-1669`), and a death
    signal that came while it ran would find the counter busy and be dropped
    (`EmoteManager.cs:1584`): no death is stamped between the pass and the
    erase. So `min` N alone sends the signal exactly once, at the Nth stamp,
    and `max` stays unset, as the counter has always been written."""
    if at is None:
        raise ValueError("Pick a deaths counter first.")
    at = int(at)
    if not d.editable(at):
        raise ValueError(f"{d.label(at)} is not in this folder, so it cannot be changed here.")
    w = d.weenie(at)
    c, why = counter_reading(d, at)
    if c is None or not c.children:
        raise ValueError(f"{d.label(at)}: {why}." if why else f"{d.label(at)} counts no deaths here.")
    wanted, after = {}, None
    for k, n in (deaths or {}).items():
        if k == AFTER_KEY:
            after = n
            continue
        kid = int(str(k).split()[-1])
        if kid not in c.signals:
            raise ValueError(f"{d.label(at)} does not count {d.label(kid)}.")
        wanted[kid] = int(n)
    enc = d.applied()
    near = _near(enc, at)
    said = []
    once = (after is True or str(after) == ONCE) if after is not None else bool(c.once)
    for kid, n in wanted.items():
        _deaths_said(enc, kid, n, near, once)
    gens = []
    if after is not None and once:
        gens, no = once_plan(d, at)
        if no:
            raise ValueError(no)
    marks = {}
    for es in w.emotes:
        if es.fields.get("category") != RECEIVE:
            continue
        stamp = next((a for a in es.actions if a.get("type") == STAMP_MY), None)
        if stamp is not None:
            marks[M.signal_key(es.fields.get("quest") or "")] = M.signal_key(stamp.get("message") or "")
    for kid, n in wanted.items():
        mark = marks.get(M.signal_key(c.signals[kid]))
        hit = 0
        for es in w.emotes:
            for a in es.actions:
                if a.get("type") == INQ_MY_SOLVES and M.signal_key(a.get("message") or "") == mark:
                    if a.get("min") != n:
                        a["min"] = n
                        hit += 1
        if hit:
            said.append(f"{d.label(at)} now waits for {n} {'death' if n == 1 else 'deaths'} of {d.label(kid)}.")
    if after is not None and once:
        said += _once_on(d, at, c.done, c.once, gens)
    elif after is not None and c.once:
        said += _once_off(d, at, c.once)
    return said or [f"{d.label(at)} waits for the same numbers as before: nothing changed."]


# ---- "Once, then remove the generator" ----------------------------------------
#
# Read in ACE (fork aadedb3, the same at 7233b0e, a server's; `Source/ACE.Server/`):
# DeleteSelf with no player as the target destroys the object running the emote
# (`WorldObjects/Managers/EmoteManager.cs:313-322`, `WorldObjects/WorldObject_Decay.cs:150-167`),
# so a counter cannot delete its generator: the generator must run DeleteSelf itself, on a
# signal it hears (a ReceiveLocalSignal set, HearLocalSignals on, the counter within its
# radius: `Entity/Landblock.cs:985-999`, `EmoteManager.cs:2055-2058`). A LocalSignal is
# heard at once, inside the sender's own action (`EmoteManager.cs:854-860`,
# `Landblock.cs:985-999`), and the counter's chain has no delay (`EmoteManager.cs:1623-1669`),
# so its order is the order things happen: the done signal, the counts erased, the private
# signal (every generator deletes itself), then the counter's own DeleteSelf - the last
# action, after which nothing of the set is left to run. A destroyed generator runs its
# GeneratorDestructionType on what it made (`WorldObjects/WorldObject.cs:882-888`,
# `WorldObjects/WorldObject_Generators.cs:527-556`): unset or Nothing leaves it, so the
# creatures still alive stay, and with the counter gone their deaths are heard by nobody.
# A removal is reported to the generator above as a Destruction (`WorldObject.cs:879-880`),
# which frees a row that is then made again if that generator makes again (`model.ever_made`):
# refused below. A landblock's instances are made afresh from the world database each time it
# loads (`Landblock.cs:204-245`, `Factories/WorldObjectFactory.cs:275-330`: a destroyed
# instance has no shard copy and is made from its weenie again), so "once" is once a load.

def once_signal(done):
    """The signal a counter written "Once…" sends its generators: its own, so the done
    signal stays free for his next event and nothing else removes them by accident."""
    return f"{done}RemoveGenerators"


def once_now(d, at):
    """`ONCE` for a deaths counter written "Once…" (`counter_reading`), else `AGAIN`."""
    c, _why = counter_reading(d, at)
    return ONCE if c is not None and c.once else AGAIN


def _once_tail(acts):
    """The signal of a QuestSuccess set's "Once…" tail (actions in order: …, LocalSignal
    <signal>, DeleteSelf, after at least one action more), or ""."""
    if (len(acts) >= 3 and acts[-1].get("type") == DELETE_SELF and acts[-2].get("type") == LOCAL_SIGNAL
            and str(acts[-2].get("message") or "").strip()):
        return acts[-2]["message"]
    return ""


def _names_of(d, wcids):
    return M._and([d.name_of(w) or str(w) for w in wcids])


def once_plan(d, at):
    """([the generators "Once…" removes], "") for the deaths counter at `at`, or
    (…, the sentence refusing it). They are every generator in the counter's spawn
    tree (`model.made_alive`) whose rows make a creature it counts. Refused: none
    there; one not in this project (Base ACE's); one, or the counter itself, that
    a generator above would make again after it is removed (`model.ever_made`), so
    "once" would not hold."""
    c, why = counter_reading(d, at)
    if c is None or not c.children:
        return [], (f"{d.label(at)}: {why}." if why else f"{d.label(at)} counts no deaths here.")
    enc = d.applied()
    near = _near(enc, at)
    gens = []
    for kid in c.children:
        for g, _rows, n in M.made_alive(enc, kid, near)[1]:
            if n > 0 and g not in gens:
                gens.append(g)
    if not gens:
        return [], (f"No generator of this project makes {_names_of(d, c.children)} here, so there is none "
                    f"to remove: choose \"{AGAIN}\".")
    for g in gens:
        if not d.editable(g):
            return gens, (f"{d.name_of(g) or g} is Base ACE's, so it cannot be changed here: make a copy for "
                          f"this project on its box, or choose \"{AGAIN}\".")
        back = [b for b in M.ever_made(enc, g, near)[1] if b not in gens]    # those go too
        if back:
            return gens, (f"{d.name_of(g) or g} is made again by {_names_of(d, back)} after it is removed, "
                          f"so it would come back: choose \"{AGAIN}\".")
    back = [g for g in M.ever_made(enc, at, near)[1] if g not in gens]
    if back:
        return gens, (f"{d.name_of(at) or at} is made again by {_names_of(d, back)} after it removes itself, "
                      f"and would count again: choose \"{AGAIN}\".")
    return gens, ""


def _once_more(d, at, gens):
    """The plain sentences after "Once…"'s head: what else each generator makes, and
    a GeneratorDestructionType of its own."""
    out = []
    for g in gens:
        w = d.peek(g)
        other = [r.get("weenie_Class_Id") for r in w.rows(D.GENERATOR)]
        c, _why = counter_reading(d, at)
        other = list(dict.fromkeys(x for x in other if x and x != at and x not in (c.children if c else ())))
        if other:
            out.append(f"{d.name_of(g) or g} also makes {_names_of(d, other)}: they are not made again either.")
        kind = D.get_prop(w, D.INT, DESTROY_TYPE)
        if kind in (DESTRUCT["Destroy"], DESTRUCT["Kill"]):
            word = "destroys" if kind == DESTRUCT["Destroy"] else "kills"
            out.append(f"{d.name_of(g) or g}'s GeneratorDestructionType {word} what it made that is still "
                       f"alive when it goes.")
    return out


def once_missing(d, at):
    """The generators a counter written "Once…" should remove that do not delete
    themselves on its signal (a hand-edited file, or one changed since): [] when
    none, or when the counter counts again."""
    c, _why = counter_reading(d, at)
    if c is None or not c.once:
        return []
    gens, _no = once_plan(d, at)
    return [g for g in gens if not (D.has_action(d.peek(g), RECEIVE, c.once, DELETE_SELF)
                                    and D.get_prop(d.peek(g), D.INT, M.HEAR))]


def _once_on(d, at, done, have, gens):
    """Write "Once…": the counter's done set ends LocalSignal <its own signal>,
    DeleteSelf; each generator deletes itself on hearing that signal, given
    HearLocalSignals within `RADIUS` where it has none (recorded, so "Count
    again" takes it back off). What is there already is kept: a counter written
    "Once…" is only given what it lacks."""
    sig = check_name("signal", have or once_signal(done))
    w = d.weenie(at)
    said = []
    if not have:
        for es in w.emotes:
            if es.fields.get("category") != QUEST_SUCCESS:
                continue
            acts = sorted(es.actions, key=_order)
            if not any(a.get("type") == LOCAL_SIGNAL and M.signal_key(a.get("message") or "")
                       == M.signal_key(done) for a in acts):
                continue
            top = max((a.get("order") or 0 for a in acts), default=-1)
            es.actions.append(D.action(top + 1, LOCAL_SIGNAL, message=sig))
            es.actions.append(D.action(top + 2, DELETE_SELF))
        said.append(f"{d.label(at)} sends \"{done}\" once: then it sends \"{sig}\" to its generators and "
                    f"deletes itself (DeleteSelf), so it never sends again.")
    rec = copy.deepcopy(d.made_by.get(at))
    gave = {"once_hear": [], "once_radius": []}
    for g in gens:
        gw = d.peek(g)
        if D.has_action(gw, RECEIVE, sig, DELETE_SELF) and D.get_prop(gw, D.INT, M.HEAR):
            continue
        gw = d.weenie(g)
        if not D.get_prop(gw, D.INT, M.HEAR):
            gave["once_hear"].append(g)
        if D.get_prop(gw, D.INT, M.HEAR_RADIUS) is None:
            gave["once_radius"].append(g)
        kept = hear(d, gw, RADIUS)
        if not D.has_action(gw, RECEIVE, sig, DELETE_SELF):
            D.add_actions(gw, RECEIVE, sig, [D.action(0, DELETE_SELF)])
        line = (f"{d.label(g)}: on hearing \"{sig}\" it deletes itself (DeleteSelf), so it makes no more; "
                f"what it made that is still alive stays")
        kind = D.get_prop(gw, D.INT, DESTROY_TYPE)
        if kind:
            line += f", or follows its own GeneratorDestructionType ({kind})"
        said.append(line + ".")
        if kept:
            said.append(kept)
    if gave["once_hear"] or gave["once_radius"]:
        rec = rec or {"template": "count_deaths", "role": "count_deaths", "group": at, "values": {}}
        v = rec.setdefault("values", {})
        for k, ws in gave.items():
            v[k] = sorted(set(v.get(k) or ()) | set(ws))
        d.made_by[at] = rec
    if said:
        said.append("Once: creatures still alive stay, and the generator and the counter are made again "
                    "when their landblock loads again.")
    return said


def _once_off(d, at, sig):
    """"Count again" for a counter written "Once…": its tail and every generator's
    set for `sig` (DeleteSelf alone) taken out, and HearLocalSignals taken back off
    where "Once…" gave it and nothing else of the generator hears now."""
    enc = d.applied()
    s = enc.signals.get(M.signal_key(sig))
    hearers = list(dict.fromkeys(u.wcid for u in (s.hearers if s else ()) if u.wcid != at))
    w = d.weenie(at)
    for es in w.emotes:
        if es.fields.get("category") != QUEST_SUCCESS:
            continue
        acts = sorted(es.actions, key=_order)
        if _once_tail(acts) and M.signal_key(_once_tail(acts)) == M.signal_key(sig):
            for a in acts[-2:]:
                es.actions.remove(a)
    said = [f"{d.label(at)} counts again: after sending it counts from 0, and it no longer removes its "
            f"generators or itself."]
    rec = copy.deepcopy(d.made_by.get(at)) or {}
    v = rec.get("values") or {}
    for g in hearers:
        if not d.editable(g):
            continue
        sets = [es for es in D.sets_for(d.peek(g), RECEIVE, sig)
                if es.actions and all(a.get("type") == DELETE_SELF for a in es.actions)]
        if not sets:
            continue
        gw = d.weenie(g)
        gw.emotes = [es for es in gw.emotes if not (es.fields.get("category") == RECEIVE
                     and M.signal_key(es.fields.get("quest") or "") == M.signal_key(sig)
                     and es.actions and all(a.get("type") == DELETE_SELF for a in es.actions))]
        if not any(es.fields.get("category") == RECEIVE for es in gw.emotes):
            gone = [t for k, t in (("once_hear", M.HEAR), ("once_radius", M.HEAR_RADIUS)) if g in (v.get(k) or ())]
            if gone:
                rows = [r for r in gw.rows(D.INT) if r.get("type") not in gone]
                if rows:
                    gw.tables[D.INT] = rows
                else:
                    gw.tables.pop(D.INT, None)
        said.append(f"{d.label(g)} no longer deletes itself on \"{sig}\".")
    for k in ("once_hear", "once_radius"):
        v.pop(k, None)
    if rec and at in d.made_by:
        d.made_by[at] = rec
    return said


# ---- his own pairs: a start on arrival, a count of players (module docstring) ---

INQ_QUEST = _ET["InqQuest"]                              # 21
STAMP_QUEST = _ET["StampQuest"]                          # 22
SCATTER = ENUMS["RegenLocationType"]["Scatter"]          # 2
SPECIFIC = ENUMS["RegenLocationType"]["Specific"]        # 4
CHECKER_LIFT = 0.05                                      # the start's checker, this far above its generator
OFF = M.EVENT_STATES["Off"]                              # 3
ARRIVAL_SIGHT = 10.0                                     # his checker's VisualAwarenessRange
ARRIVAL_REGEN = 10.0                                     # his start generator's RegenerationInterval
SAYER_SETUP = 0x02000D79                                 # his Room 1 controller's Setup: a generator that says a line
COUNTERS, COUNT_RADIUS, COUNT_REGEN = 10, 5.0, 0.5       # his counter generator's
DEFAULT_SIGHT = 18                                       # Monster_Awareness.VisualAwarenessRange_Default
MOST_BANDS = 9
COUNT_HEARS = 200                                        # his controller's HearLocalSignalsRadius


def _without(pairs, *names):
    return [(n, v) for n, v in pairs if n not in names]


def _helper_gen(d, name, init, mx, regen, hears, seen=False):
    """A Creature generator as his are: the player check's generator's weenie
    with these counts and this RegenerationInterval. `seen`: not hidden by
    Visibility, so what it says reaches players (the module docstring, "The line
    told to players"), but drawn tiny and UiHidden."""
    ints = _without(CHECK_GEN_INTS, "MaxGeneratedObjects", "InitGeneratedObjects") + [
        ("MaxGeneratedObjects", int(mx)), ("InitGeneratedObjects", int(init))]
    if hears:
        ints += [("HearLocalSignals", 1), ("HearLocalSignalsRadius", CHECK_RADIUS)]
    floats = _without(CHECK_GEN_FLOATS, "RegenerationInterval") + [("RegenerationInterval", float(regen)),
                                                                   ("HeartbeatInterval", 5)]
    bools = CHECK_GEN_BOOLS
    if seen:
        bools = [b for b in CHECK_GEN_BOOLS if b[0] != "Visibility"] + [("UiHidden", True)]
        floats = floats + [("DefaultScale", 0.01)]
    gen = _creature(d, name, ints, bools, floats, CHECK_GEN_SKILLS, [b[0] for b in _BODY], True)
    if seen:
        D.set_prop(gen, D.DID, _PD["Setup"], SAYER_SETUP)
    for n, v in CHECK_STRINGS:
        D.set_prop(gen, D.STRING, _PS[n], v)
    return gen


def _helper_row(d, gen, wcid, init, mx, where, delay=0, up=0.0):
    """`up`: a Specific row's offset straight up from the generator (origin_Z)."""
    r = D.gen_row(gen.class_id, wcid, 1)
    r["init_Create"], r["max_Create"], r["where_Create"], r["delay"] = int(init), int(mx), where, delay
    if up:
        r["origin_Z"] = up
    D._refresh_comment(d, r)
    gen.tables[D.GENERATOR] = [r]


def _stem(text, what):
    text = str(text or "").strip()
    if not text:
        raise ValueError(f"Give the {what} a name.")
    return text


def _place(d, at, gen):
    """Hang the new generator under the box, or make it the tree's first node."""
    if at is None:
        d.start = gen.class_id
    return _attach(d, at, gen)


def _quest_note(*names):
    listed = " and ".join(f"\"{n}\"" for n in names)
    return (f"{listed} must not be {'a quest' if len(names) == 1 else 'quests'} in the server's quest table: "
            f"a quest there of that name brings its own timer and solve limit.")


def arrival_start(d, at, stem, signal, off_signal, text="", sight=ARRIVAL_SIGHT):
    """The author's "Room 1 Start" pair (module docstring): the first player to
    come near sends the start signal once; the off signal arms it again."""
    stem = _stem(stem, "generator")
    signal, off = check_name("signal", signal), check_name("signal", off_signal)
    wake, mark = camel(f"{stem} Seen"), f"{signal}Started"
    if len({M.signal_key(s) for s in (signal, off, wake)}) != 3:
        raise ValueError(f"The start signal, the off signal and the checker's own signal (\"{wake}\") must be "
                         f"three different names.")
    sight = float(sight)
    if sight <= 0:
        raise ValueError("How far the checker sees must be above 0.")
    text = str(text or "").strip()
    gen = _helper_gen(d, f"{stem} Gen", 1, 2, ARRIVAL_REGEN, True, seen=bool(text))
    chk = _creature(d, stem, CHECKER_INTS + [("HearLocalSignals", 1), ("HearLocalSignalsRadius", CHECK_RADIUS)],
                    CHECKER_BOOLS, CHECKER_FLOATS + [("VisualAwarenessRange", float(sight))], CHECKER_SKILLS,
                    CHECKER_BODY, False)
    _set(chk, NEW_ENEMY, None, [D.action(0, LOCAL_SIGNAL, message=wake), D.action(1, DELETE_SELF)])
    _helper_row(d, gen, chk.class_id, 1, 2, SPECIFIC, 0.5, up=CHECKER_LIFT)
    asked = f"{mark}@NotYet"
    _set(gen, RECEIVE, wake, [D.action(0, INQ_MY, message=asked)])
    _set(gen, QUEST_FAILURE, asked, ([D.action(0, LOCAL_BROADCAST, message=text)] if text else [])
         + [D.action(0, LOCAL_SIGNAL, message=signal), D.action(0, STAMP_MY, message=mark)])
    _set(gen, RECEIVE, off, [D.action(0, ERASE_MY, message=mark)])
    looks = (f"a Creature nobody can attack, drawn at a hundredth of its size (DefaultScale 0.01) and UiHidden. It "
             f"is not hidden with Visibility, as ACE sends nothing an invisible weenie says to a player, and it "
             f"tells players the line" if text else "a Creature nobody sees or can attack")
    said = [f"A new generator {d.label(gen.class_id)}: {looks}. It keeps one "
            f"checker standing on it (InitGeneratedObjects 1, MaxGeneratedObjects 2; its row 1 at a time, at "
            f"most 2, made {CHECKER_LIFT:g} m above it), made at its first regeneration and again, after one has gone, at "
            f"the next (RegenerationInterval {ARRIVAL_REGEN:g}).",
            f"A new checker {d.label(chk.class_id)}: a Creature no player sees or can attack, that never "
            f"moves. A player within {sight:g} of it (VisualAwarenessRange) wakes it - when the player moves, "
            f"and 0.75 seconds after it is made if a player is already there - and it sends \"{wake}\" and "
            f"deletes itself.",
            f"On hearing \"{wake}\" (within {CHECK_RADIUS}) the generator asks itself whether the room is "
            f"started (InqMyQuest \"{mark}\"). Not yet: "
            + (f"players near it are told \"{text}\" (LocalBroadcast), " if text else "")
            + f"it sends \"{signal}\" and marks itself started (StampMyQuest). Started already: nothing. So "
              f"\"{signal}\" is sent once, by the first player to arrive.",
            f"On hearing \"{off}\" it forgets that it started (EraseMyQuest): the next player to wake a "
            f"checker starts the room again - within about {ARRIVAL_REGEN:g} seconds if one is still there.",
            f"Only this generator hears \"{signal}\" and \"{off}\" yet: give \"{signal}\" to what should "
            f"start, and send \"{off}\" from what ends the room (a player check's give-up signal, say).",
            "Not counted as a player: one who is not attackable (an admin made so), teleporting or hidden. "
            "A player's combat pet wakes the checker too.",
            _quest_note(mark)]
    return said + _place(d, at, gen)


def count_players(d, at, stem, mark, plus_signal, counters=COUNTERS, radius=COUNT_RADIUS, sight=0.0):
    """The author's "MyProject Counter" pair (module docstring): each player near is
    marked once and a "plus one" signal is sent for each."""
    stem = _stem(stem, "counter")
    mark = check_name("mark", mark)
    plus = check_name("signal", plus_signal)
    counters, radius, sight = int(counters), float(radius), float(sight or 0)
    if not 1 <= counters <= 100:
        raise ValueError("The counters are 1 to 100.")
    if radius <= 0:
        raise ValueError("How far the counters are scattered must be above 0.")
    if sight < 0:
        raise ValueError("How far a counter sees is 0 (ACE's own 18) or more.")
    gen = _helper_gen(d, f"{stem} Gen", counters, counters, COUNT_REGEN, False)
    D.set_prop(gen, D.FLOAT, _PF["GeneratorRadius"], radius)
    cnt = _creature(d, stem, CHECKER_INTS + [("HearLocalSignals", 1), ("HearLocalSignalsRadius", CHECK_RADIUS)],
                    CHECKER_BOOLS, CHECKER_FLOATS + ([("VisualAwarenessRange", sight)] if sight else []),
                    CHECKER_SKILLS, CHECKER_BODY, False)
    _set(cnt, NEW_ENEMY, None, [D.action(0, INQ_QUEST, message=mark)])
    _set(cnt, QUEST_SUCCESS, mark, [D.action(0, DELETE_SELF)])
    _set(cnt, QUEST_FAILURE, mark, [D.action(0, STAMP_QUEST, message=mark), D.action(0, LOCAL_SIGNAL, message=plus),
                                    D.action(0, DELETE_SELF)])
    first = max(1, counters // 2)
    _helper_row(d, gen, cnt.class_id, first, counters, SCATTER)
    sees = f"{sight:g}" if sight else f"{DEFAULT_SIGHT} (ACE's own, as it has no VisualAwarenessRange)"
    said = [f"A new generator {d.label(gen.class_id)}: a Creature nobody sees or can attack. It keeps counters "
            f"scattered within {radius:g} of itself (GeneratorRadius; the row's where_Create is Scatter): "
            f"InitGeneratedObjects and MaxGeneratedObjects {counters}, its row {first} at a time and at most "
            f"{counters}, topped up every {COUNT_REGEN:g} seconds (RegenerationInterval).",
            f"A new counter {d.label(cnt.class_id)}: a Creature no player sees or can attack, that never "
            f"moves. A player within {sees} of one wakes it, and it asks that player about the mark "
            f"\"{mark}\" (InqQuest, on the player). Not marked: it marks the player (StampQuest), sends "
            f"\"{plus}\" and deletes itself. Marked already: it only deletes itself. So \"{plus}\" is sent once "
            f"for each player.",
            f"The mark is kept on the character. If the server's quest table has no quest named \"{mark}\" it "
            f"never runs out: a player marked is not counted again until something erases the mark "
            f"(EraseQuest on that player). If it has one, that quest's MinDelta is how long before the player "
            f"counts again.",
            f"Nothing hears \"{plus}\" yet: a building block that counts them is \"Starts an event by player count\".",
            "Not counted: a player who is not attackable (an admin made so), teleporting or hidden. A "
            "player's combat pet wakes a counter too and is counted as a player would be."]
    return said + _place(d, at, gen)


def bands_of(text):
    """The bands typed, as [(from, to, event)]: "1-3 SmallEvent, 4-6 MidEvent"
    (a single number is where the band begins; it runs to the next band)."""
    out = []
    for part in str(text or "").replace(";", ",").replace("\n", ",").split(","):
        words = part.replace(":", " ").split()
        if not words:
            continue
        if len(words) != 2:
            raise ValueError(f"\"{part.strip()}\": a band is a count or a range and an event, as in "
                             f"\"1-3 SmallEvent\".")
        lo, _dash, hi = words[0].partition("-")
        if not lo.isdigit() or (hi and not hi.isdigit()) or (_dash and not hi):
            raise ValueError(f"\"{words[0]}\" is not a count or a range of counts, as in 4 or 4-6.")
        out.append([int(lo), int(hi) if hi else None, check_name("event", words[1])])
    if not out:
        raise ValueError("Give the bands: the player counts and the event each starts, as in "
                         "\"1-3 SmallEvent, 4-6 MidEvent\".")
    if len(out) > MOST_BANDS:
        raise ValueError(f"At most {MOST_BANDS} bands.")
    for i, band in enumerate(out):
        nxt = out[i + 1][0] if i + 1 < len(out) else None
        if band[1] is None:
            band[1] = nxt - 1 if nxt is not None else TIMER_MAX
        if band[0] < 0 or band[1] < band[0] or (nxt is not None and nxt <= band[1]):
            raise ValueError("The bands go up from 0 and do not overlap: \"1-3 A, 4-6 B, 7-9 C\".")
    if len({M.event_key(e) for _lo, _hi, e in out}) != len(out):
        raise ValueError("Each band starts an event of its own.")
    return [tuple(b) for b in out]


def stops_of(text, rows):
    """The events each band stops, typed as "1-3: OldEvent OtherEvent; 4-6: OldEvent":
    the band is named by the count it begins at. Returns {band's from: [events]};
    nothing typed is {}."""
    out = {}
    starts_at = {lo for lo, _hi, _e in rows}
    for part in str(text or "").replace("\n", ";").split(";"):
        if not part.strip():
            continue
        head, colon, rest = part.partition(":")
        lo = head.strip().partition("-")[0]
        if not colon or not lo.isdigit() or int(lo) not in starts_at:
            raise ValueError(f"\"{part.strip()}\": name the band by the count it begins at, then a colon and "
                             f"the events it stops, as in \"4-6: OldEvent\".")
        events = [check_name("event", e) for e in rest.replace(",", " ").split()]
        if not events:
            raise ValueError(f"\"{part.strip()}\": name at least one event after the colon.")
        if int(lo) in out:
            raise ValueError(f"The band beginning at {lo} is given twice.")
        out[int(lo)] = events
    return out


def _event_file(d, event, said):
    """Write the event's file with the draft, unless it already has one."""
    have = d.event_defined(event)
    if have:
        said.append(f"The event \"{event}\" already has a file ({have}): none is written.")
        return None
    f = d.add_event(event, OFF)
    said.append(f"A new event file {f.path}: \"{event}\", Off when the server starts, so StartEvent can turn "
                f"it on (a Disabled event could not be started).")
    return f


def count_starts(d, at, name, plus_signal, bands, shared_event="", reset_signal="", event_files=True,
                 radius=COUNT_HEARS, stops=""):
    """The author's "HoshEventCounter" (module docstring): a controller that
    counts "plus one" signals and, each time, starts the event of the band the
    count is in, asked from the highest band down. Bands still to be given
    (`needs.is_token`: the block added with that field empty) make the building
    block with no counting yet; `band_sets` gives it its sets once they are."""
    from . import needs as NE
    name = _stem(name, "building block")
    pending = NE.is_token(bands)
    plus, rows, shared, stopped, reset = starts_values(plus_signal, None if pending else bands, shared_event,
                                                       reset_signal, stops)
    w = controller(d, name)
    hear(d, w, radius)
    if pending:
        said = [f"A new building block {d.label(w.class_id)}: a Creature nobody sees or can attack, as Base ACE's "
                f"own building blocks are. It counts nothing and starts no event until its player counts and "
                f"their events are given (the flag beside its box)."]
    else:
        said = band_sets(d, w, name, plus, rows, shared, stopped, reset, event_files, radius)
    if at is not None:
        said += D.add_spawn(d, at, w.class_id, 1)
    return said


def starts_values(plus_signal, bands, shared_event="", reset_signal="", stops=""):
    """count_starts' answers checked: (plus, the bands' rows - None when `bands` is None -,
    shared, the stops, reset)."""
    plus = check_name("signal", plus_signal)
    reset = str(reset_signal or "").strip()
    if reset:
        reset = check_name("signal", reset)
    if reset and M.signal_key(reset) == M.signal_key(plus):
        raise ValueError("The signal that forgets the count must differ from the plus-one signal.")
    shared = check_name("event", shared_event) if str(shared_event or "").strip() else ""
    if bands is None:
        return plus, None, shared, {}, reset
    rows = bands_of(bands)
    if shared and M.event_key(shared) in {M.event_key(e) for _lo, _hi, e in rows}:
        raise ValueError("The event every band starts must differ from the bands' own.")
    stopped = stops_of(stops, rows)
    for lo, _hi, e in rows:
        for s in stopped.get(lo, ()):
            if M.event_key(s) in {M.event_key(e), M.event_key(shared) if shared else None}:
                raise ValueError(f"A band cannot stop the event it starts: \"{s}\".")
    return plus, rows, shared, stopped, reset


def band_sets(d, w, name, plus, rows, shared, stopped, reset, event_files=True, radius=COUNT_HEARS):
    """count_starts' counting on its building block `w`: its emote sets and the bands' event
    files; returns what it says."""
    count = f"{camel(name)}Count"

    def starts(band):
        """The band's StopEvents, if it has any, then its StartEvents."""
        event = band[2]
        return ([D.action(0, STOP_EVENT, message=e) for e in stopped.get(band[0], ())]
                + [D.action(0, START_EVENT, message=e) for e in ((event, shared) if shared else (event,))])

    def ask(band):
        lo, hi, _e = band
        return D.action(0, INQ_MY_SOLVES, message=f"{count}@{lo}-{hi}", min=lo, max=hi)
    down = rows[::-1]                                   # the highest band first, as his asks
    first = [ask(down[0])] if len(down) > 1 else starts(down[0])
    _set(w, RECEIVE, plus, [D.action(0, STAMP_MY, message=count)] + first)
    for i, band in enumerate(down[:-1]):
        quest = f"{count}@{band[0]}-{band[1]}"
        _set(w, QUEST_SUCCESS, quest, starts(band))
        _set(w, QUEST_FAILURE, quest, [ask(down[i + 1])] if i + 2 < len(down) else starts(down[-1]))
    if reset:
        _set(w, RECEIVE, reset, [D.action(0, ERASE_MY, message=count)])
    low = rows[0]
    said = [f"A new building block {d.label(w.class_id)}: a Creature nobody sees or can attack, as Base ACE's own "
            f"building blocks are. Each \"{plus}\" it hears within {int(radius)} of it adds one to a count kept "
            f"in its own memory (StampMyQuest \"{count}\"), and it then asks which band the count is in, "
            f"from the highest down (InqMyQuestSolves), and starts that band's event (StartEvent): "
            + "; ".join(f"{lo} to {hi}: \"{e}\"" for lo, hi, e in rows[1:][::-1])
            + (f"; and when the count is in none of those, \"{low[2]}\"." if len(rows) > 1
               else f"every time, \"{low[2]}\".")
            + (f" Every band also starts \"{shared}\"." if shared else ""),
            "It asks again on every plus-one: as players are counted each band's event is started in turn as "
            "the count crosses into it, and the events of the bands below are already started by then. "
            + ("Only the stops named below stop an event." if stopped else "Nothing here stops an event.")
            + (f" The lowest band's own numbers are not asked: \"{low[2]}\" is started whenever the count is "
               f"outside every other band, above the highest too." if len(rows) > 1 else "")]
    for lo, hi, e in rows:
        if stopped.get(lo):
            said.append(f"The band {lo} to {hi} also stops " + ", ".join(f"\"{s}\"" for s in stopped[lo])
                        + f" (StopEvent, before it starts \"{e}\").")
    if not reset:
        said.append("Nothing makes it forget the count: it counts on from where it was until it is deleted or "
                    "its landblock unloads. Name a signal under \"Forget the count on hearing\" to start over.")
    else:
        said.append(f"On hearing \"{reset}\" it forgets the count (EraseMyQuest).")
    if event_files:
        for event in [e for _lo, _hi, e in rows] + ([shared] if shared else []):
            _event_file(d, event, said)
    said.append("An event the server does not have, or one that is Disabled, is not started; event names are "
                "matched whatever their case. The count is in its memory only. " + _quest_note(count))
    return said


def new_event(d, at, event, state="Off"):
    """A new event: its file, written with the draft (module docstring)."""
    event = check_name("event", event)
    if state not in ("Off", "On"):
        raise ValueError("A new event is Off or On when the server starts.")
    have = d.event_defined(event)
    if have:
        raise ValueError(f"The event \"{event}\" already has a file: {have}.")
    f = d.add_event(event, M.EVENT_STATES[state])
    return [f"A new event file {f.path}: \"{event}\", {state} when the server starts. "
            + ("StartEvent (a signal's \"start an event\", or a lever) turns it on, StopEvent turns it off; a "
               "generator follows it with GeneratorEvent and GeneratorTimeType Event."
               if state == "Off" else "It runs from the server's start until a StopEvent.")]


# ---- the generator kinds (module docstring) ---------------------------------------

CAMP_TICK = 5.0                                          # a camp's RegenerationInterval


def _named_gen(d, gen_name, wcid, suffix, full, regen):
    name = str(gen_name or "").strip() or f"{d.name_of(wcid) or wcid} {suffix}"
    return new_generator(d, name, full, regen)


def _seconds(value, what, least=0.0):
    value = float(value)
    if value < least or (least == 0 and value < 0):
        raise ValueError(f"{what} must be {'above 0' if least else '0 or more'} seconds.")
    return value


def camp(d, at, wcid=None, name="", kind="creature", count=1, gen_name="", delay=60.0):
    """A generator that keeps `count` of one weenie alive, each replaced
    `delay` seconds after it is destroyed (module docstring)."""
    delay, count = _seconds(delay, "The respawn delay"), int(count)
    said, wcid = _weenie_or_stub(d, wcid, name, kind)
    tick = min(CAMP_TICK, delay) if delay >= 1 else 1.0
    gen = _named_gen(d, gen_name, wcid, "Camp", True, tick)
    said += D.add_spawn(d, gen.class_id, wcid, count)
    gen.rows(D.GENERATOR)[0]["delay"] = delay
    said.insert(0, f"A new camp {d.label(gen.class_id)}: it makes {count} of {d.label(wcid)} as soon as it is in "
                   f"the world and keeps {count} alive. When one is destroyed the row waits {delay:g} seconds "
                   f"(its delay; the wait starts again with each one destroyed) and the next is made at the "
                   f"generator's following regeneration, every {tick:g} seconds: so {delay:g} to "
                   f"{delay + tick:g} seconds later.")
    return said + _place(d, at, gen)


def _once_row(r):
    """A generator row made "once": freed by a death (when_Create Destruction, as
    `draft.gen_row` writes every row) and then not picked again for
    `model.ONCE_DELAY` seconds (module docstring, *Once*)."""
    r["delay"] = M.ONCE_DELAY


def one_shot(d, at, wcid=None, name="", kind="creature", count=1, gen_name=""):
    """A generator that makes `count` of one weenie once and never again (module docstring)."""
    count = int(count)
    said, wcid = _weenie_or_stub(d, wcid, name, kind)
    gen = _named_gen(d, gen_name, wcid, "Once Gen", True, CAMP_TICK)
    said += D.add_spawn(d, gen.class_id, wcid, count)
    _once_row(gen.rows(D.GENERATOR)[0])
    said.insert(0, f"A new generator {d.label(gen.class_id)}: it makes {count} of {d.label(wcid)} as soon as it "
                   f"is in the world, and never again. Its row is freed when one dies (when_Create "
                   f"Destruction), but then waits {M.ONCE_DELAY:.0f} seconds, about 31 years, before it may "
                   f"be picked again (its delay), so nothing is made again while the generator lives. It "
                   f"starts over only when the generator itself is made again: when its landblock loads "
                   f"again.")
    placed = _place(d, at, gen)
    if at is not None:
        # made by a box: once all it made are gone the generator removes itself
        # (WorldObject_Generators.cs:569-572), freeing the box's row; that row waits too
        for r in d.weenie(at).rows(D.GENERATOR):
            if r.get("weenie_Class_Id") == gen.class_id:
                _once_row(r)
        placed.append(f"{d.label(at)}'s row for {d.label(gen.class_id)} waits the same {M.ONCE_DELAY:.0f} "
                      f"seconds once it is freed: when every one it made is gone the generator removes "
                      f"itself, and without the wait {d.label(at)} would make a new one.")
    return said + placed


def ladder(weights):
    """The rising probabilities ACE rolls against, for rows of these weights."""
    total, top, out = float(sum(weights)), 0.0, []
    for w in weights:
        top += w
        out.append(round(top / total, 6))
    out[-1] = 1.0
    return out


def chances(rungs, top=None):
    """Each row's real chance, as the server rolls a ladder of these rungs: one roll
    from 0 up to `top` - the ladder's own top, or 1 while a row always made (-1) still
    has room (GetTotalProbability, WorldObject_Generators.cs:184-213 at aadedb3) - and
    the first rung above it is made, so a rung above the top is cut at it (ThreadSafeRandom.cs:17-21
    gives [0, top)). A top of 0 makes none."""
    top = rungs[-1] if top is None and rungs else top
    out, last = [], 0.0
    for r in rungs:
        r = min(r, top) if top is not None else r
        out.append((r - last) / top if top else 0.0)
        last = r
    return out


def choices_of(d, text):
    """What was typed for "one of several", as [(wcid, weight)]: "1461 50, 7 30"."""
    out = []
    for part in str(text or "").replace(";", ",").replace("\n", ",").split(","):
        words = part.replace(":", " ").replace("%", " ").split()
        if not words:
            continue
        if len(words) != 2 or not words[0].isdigit():
            raise ValueError(f"\"{part.strip()}\": each is a WCID and its share, as in \"1461 50\".")
        try:
            share = float(words[1])
        except ValueError:
            share = 0
        if share <= 0:
            raise ValueError(f"\"{words[1]}\" is not a share above 0.")
        wcid = int(words[0])
        if not d.name_of(wcid):
            raise ValueError(f"{wcid} is neither in this folder nor one of Base ACE's weenies.")
        out.append((wcid, share))
    if len(out) < 2:
        raise ValueError("Give at least two: each a WCID and its share, as in \"1461 50, 7 30, 23 20\".")
    return out


def pick_one(d, at, name, choices, regen=60.0):
    """A generator with several rows of which one, chosen by chance, is alive
    at a time (module docstring). Choices still to be given (`needs.is_token`)
    make the generator with no rows; `pick_rows` gives them once they are."""
    from . import needs as NE
    name = _stem(name, "generator")
    regen = _seconds(regen, "How often it makes one again", 0.001)
    picks = None if NE.is_token(choices) else choices_of(d, choices)
    gen = new_generator(d, name, True, regen)
    if picks is None:
        said = [f"A new generator {d.label(gen.class_id)}: it makes nothing until the weenies it picks from are "
                f"given (the flag beside its box)."]
    else:
        said = pick_rows(d, gen, picks, regen)
    return said + _place(d, at, gen)


def pick_rows(d, gen, picks, regen):
    """pick_one's rows on its generator: one roll among `picks`; returns what it says."""
    rungs = ladder([s for _w, s in picks])
    for (wcid, _s), rung in zip(picks, rungs):
        D.add_spawn(d, gen.class_id, wcid, 1, rung)
    real = chances(rungs)          # rolled rows alone leave the generator at one alive (`draft.fit_counts`)
    said = [f"A new generator {d.label(gen.class_id)}: one thing alive at a time (InitGeneratedObjects and "
            f"MaxGeneratedObjects 1), chosen by one roll each time: "
            + "; ".join(f"{d.label(w)} {c * 100:.4g}%" for (w, _s), c in zip(picks, real))
            + f". The rows' probabilities are the rising ladder ACE rolls against ("
            + ", ".join(f"{r:g}" for r in rungs)
            + f"), not each one's chance. When what it made is destroyed it rolls again at its next "
              f"regeneration, every {regen:g} seconds."]
    return said


def boss_adds(d, at, wcid=None, name="", kind="creature", count=1, adds_wcid=0, adds=2, every=CREATURE_REGEN):
    """A creature under the box that spawns `adds` of another while it lives
    (`creature_spawns`, with how often)."""
    adds, adds_wcid = int(adds), int(adds_wcid or 0)
    every = _seconds(every, "How often it tops them up", 0.001)
    if adds < 1:
        raise ValueError("It spawns at least one.")
    if not d.name_of(adds_wcid):
        raise ValueError(f"{adds_wcid} is neither in this folder nor one of Base ACE's weenies: give the WCID "
                         f"of what the boss spawns.")
    said, boss = _weenie_or_stub(d, wcid, name, kind)
    if not d.editable(boss) or d.peek(boss).type not in CREATURE_TYPES:
        raise ValueError(f"{d.label(boss)} is not a Creature in this folder, so it cannot be given what it "
                         f"spawns: copy it into the project first.")
    if adds_wcid == boss:
        raise ValueError("A boss cannot spawn itself.")
    if at is None:
        d.start = boss
    else:
        said += add_child(d, at, SPAWN, boss, count=int(count))
    said += D.add_spawn(d, boss, adds_wcid, adds)
    D.set_prop(d.weenie(boss), D.FLOAT, _PF["RegenerationInterval"], every)
    said.append(f"{d.label(boss)} makes {adds} of {d.label(adds_wcid)} as soon as it is in the world and tops "
                f"them up every {every:g} seconds while it lives (RegenerationInterval; a creature makes its "
                f"rows only at a regeneration). What it made stays when it dies, unless it has a "
                f"GeneratorDestructionType.")
    return said


def reward(d, at, wcid=None, name="", kind="item", count=1, gen_name="", signal="", seconds=60.0, radius=RADIUS):
    """A generator that makes a weenie on hearing a signal and, some seconds
    later, deletes itself and what it made (module docstring)."""
    signal = check_name("signal", signal)
    seconds = _seconds(seconds, "How long it stays", 0.001)
    said, wcid = _weenie_or_stub(d, wcid, name, kind)
    gen = _named_gen(d, gen_name, wcid, "Reward Gen", False, 0)
    D.set_prop(gen, D.INT, M.INIT_GENERATED, 0)
    D.set_prop(gen, D.INT, M.MAX_GENERATED, 0)
    said += D.add_spawn(d, gen.class_id, wcid, int(count))
    D.set_prop(gen, D.INT, M.INIT_GENERATED, 0)
    hear(d, gen, radius, new=True)
    D.set_prop(gen, D.INT, DESTROY_TYPE, DESTRUCT["Destroy"])
    D.add_actions(gen, RECEIVE, signal, [D.action(0, GENERATE), D.action(1, DELETE_SELF, delay=seconds)])
    said.insert(0, f"A new generator {d.label(gen.class_id)}: it makes nothing until it hears \"{signal}\" within "
                   f"{int(radius)} of it; then it makes {int(count)} of {d.label(wcid)} (Generate) and, {seconds:g} "
                   f"seconds later, deletes itself and what it made that is still there (DeleteSelf after a "
                   f"delay, GeneratorDestructionType Destroy). While it waits it hears no other signal. A "
                   f"generator above it makes a fresh one at its next regeneration, which waits for "
                   f"\"{signal}\" again.")
    return said + _place(d, at, gen)


# ---- a stopgap: an event's timer (module docstring) ------------------------------

KEEP_ALIVE = 80007                                       # ACE's Landblock KeepAlive (Landblock.cs:649)
STOPGAP_LABEL = "Stopgap"
MOTION = _ET["Motion"]                                   # 5
_MC = ENUMS["MotionCommand"]
WAVE, BOW_DEEP, POINT = _MC["Wave"], _MC["BowDeep"], _MC["Point"]
STOPGAP_REGEN, STOPGAP_DELAY = 60.0, 10.0                # 9265's RegenerationInterval and GeneratorInitialDelay
HOLDER_REGEN = 300.0                                     # 73210's RegenerationInterval
FIRST_BEAT = 5.0                                         # the first heartbeat comes 0-5 s after it is made
STEP, LAST_STEP = 2.0, 10.0                              # 9275's delays


def stopgap_actions(seconds, stops, own):
    """The HeartBeat set's actions, as 9275 has them (module docstring)."""
    acts = [D.action(0, MOTION, delay=STEP, motion=WAVE)]
    for i, e in enumerate(stops):
        if i:
            acts.append(D.action(0, MOTION, delay=STEP, motion=BOW_DEEP if i == 1 else POINT))
        acts.append(D.action(0, STOP_EVENT, delay=float(seconds) if i == 0 else STEP, message=e))
    if stops:
        acts.append(D.action(0, MOTION, delay=STEP, motion=POINT))
    acts.append(D.action(0, STOP_EVENT, delay=LAST_STEP if stops else float(seconds), message=own))
    return [dict(a, order=i) for i, a in enumerate(acts)]


def stopgap_timeline(event, seconds=5400.0, stops=(), keep_alive=True, margin=60.0):
    """(one plain sentence of what will happen, the timeline as lines, the
    seconds at the latest it ends): the form's words, and `stopgap`'s own."""
    from .canvas import span_words
    seconds, margin = float(seconds), float(margin)
    stops = [s for s in stops or () if str(s).strip()]
    event = str(event or "").strip() or "its event"
    at, lines = 0.0, [f"0s: its first heartbeat, 0-{FIRST_BEAT:g} s after it is made, starts the timer"]
    for a in stopgap_actions(seconds, stops, event):
        at += a["delay"]
        if a["type"] == STOP_EVENT:
            lines.append(f"{span_words(at)} after: stops \"{a['message']}\""
                         + (" - its own event, which ends it" if a["message"] == event else ""))
    latest = FIRST_BEAT + at
    named = ", ".join(f"\"{s}\"" for s in stops)
    sentence = (f"While \"{event}\" is on, a stopgap waits {span_words(seconds)}"
                + (f", then stops {named}" if stops else "")
                + f". It ends when \"{event}\" stops, or after {span_words(latest)} at the latest"
                + (f"; the landblock stays loaded until then (at most {span_words(latest + margin)})."
                   if keep_alive else "."))
    lines.append(f"to finish early: stop \"{event}\" (a box's Signal menu, \"stop an event\", or a lever)")
    if keep_alive:
        lines.append(f"{span_words(latest + margin)} at the latest: the keep-alive holder's Lifespan runs out "
                     f"(a backstop: it goes with the event)")
    return sentence, lines, latest


def stopgap_explain(values):
    """The form's live sentence and tooltip (`Template.explain`); an answer
    `stopgap` would refuse raises its ValueError."""
    if str(values.get("event") or "").strip():
        check_name("event", values["event"])
    for s in values.get("stops", ()) or ():
        check_name("event", s)
    _seconds(values.get("seconds", 5400.0), "The time it runs", 1.0)
    sentence, lines, _latest = stopgap_timeline(values.get("event"), values.get("seconds", 5400.0),
                                                values.get("stops", ()), values.get("keep_alive", True),
                                                values.get("margin", 60.0))
    return sentence, "\n".join(lines)


def stopgap(d, at, name, event, seconds=5400.0, stops=(), keep_alive=True, margin=60.0, event_file=True):
    """An event generator making a stopgap that stops `stops` after `seconds`,
    then its own `event`, and a keep-alive holder with ACE's 80007 under it
    (module docstring)."""
    name = _stem(name, "stopgap")
    event = check_name("event", event)
    seconds, margin = _seconds(seconds, "The time it runs", 1.0), _seconds(margin, "The margin")
    stops = [check_name("event", s) for s in stops or () if str(s).strip()]
    if any(M.event_key(s) == M.event_key(event) for s in stops):
        raise ValueError(f"\"{event}\" is the stopgap's own event: it is stopped last by itself, so leave it "
                         f"out of the events it stops.")
    sentence, _lines, latest = stopgap_timeline(event, seconds, stops, keep_alive, margin)
    gen = new_generator(d, f"{name} Gen", True, STOPGAP_REGEN)
    D.set_prop(gen, D.STRING, M.GENERATOR_EVENT, event)
    D.set_prop(gen, D.INT, M.TIME_TYPE, M.TIME_EVENT)
    D.set_prop(gen, D.INT, M.END_DESTRUCT, DESTRUCT["Destroy"])
    D.set_prop(gen, D.FLOAT, M.INITIAL_DELAY, STOPGAP_DELAY)
    sg = _creature(d, name, _BOTH_INTS + [("CreatureType", 31), ("Mass", 120), ("Level", 15),
                                          ("ShowableOnRadar", 0), ("PlayerKillerStatus", 16)],
                   CHECK_GEN_BOOLS, _BOTH_FLOATS + [("HeartbeatInterval", 5)], CHECK_GEN_SKILLS,
                   [b[0] for b in _BODY], True, kind=GENERATORS, label=STOPGAP_LABEL)
    for n, v in CHECK_STRINGS:
        D.set_prop(sg, D.STRING, _PS[n], v)
    _set(sg, HEARTBEAT, None, stopgap_actions(seconds, stops, event), NON_COMBAT, READY)
    said = [sentence,
            f"A new event generator {d.label(gen.class_id)}: while \"{event}\" is on it makes the stopgap "
            f"(GeneratorEvent, GeneratorTimeType Event, RegenerationInterval {STOPGAP_REGEN:g}, "
            f"GeneratorInitialDelay {STOPGAP_DELAY:g}); when the event stops, everything it made is destroyed "
            f"(GeneratorEndDestructionType Destroy).",
            f"A new stopgap {d.label(sg.class_id)} (Template \"Stopgap\"): an unattackable Creature seen only in "
            f"admin vision, whose HeartBeat set waves, stops each event in turn with a bow or a point between, "
            f"and last stops \"{event}\" itself."]
    said += D.add_spawn(d, gen.class_id, sg.class_id, 1)
    if keep_alive:
        holder = new_generator(d, f"{name} Keep Alive", True, HOLDER_REGEN)
        D.set_prop(holder, D.INT, DESTROY_TYPE, DESTRUCT["Destroy"])
        D.set_prop(holder, D.INT, LIFESPAN, int(round(latest + margin)))
        said.append(f"A new keep-alive holder {d.label(holder.class_id)}: it makes ACE's Landblock KeepAlive "
                    f"({KEEP_ALIVE}) at its own spot, which keeps the landblock loaded with no player there; "
                    f"when the event stops it is destroyed with the stopgap and takes the keep-alive with it "
                    f"(GeneratorDestructionType Destroy), and its Lifespan of {int(round(latest + margin))} "
                    f"seconds is a backstop.")
        said += D.add_spawn(d, holder.class_id, KEEP_ALIVE, 1)
        said += D.add_spawn(d, gen.class_id, holder.class_id, 1)
    _event_file(d, event, said) if event_file else None
    for e in stops:
        if not d.event_defined(e):
            said.append(f"No file read defines \"{e}\": check its name, or the server may not have it.")
    return said + _place(d, at, gen)


# ---- what the panel shows ----------------------------------------------------

@dataclass
class Param:
    key: str
    label: str
    kind: str              # text, signal, event, number, decimal, check, choice, radio, spawns, children, controller, nodes, events
    default: object = ""
    tip: str = ""
    choices: tuple = ()
    note: str = ""         # a radio choice's short line under its buttons


@dataclass
class Template:
    key: str
    title: str
    blurb: str
    fn: object
    params: list = field(default_factory=list)
    needs_node: bool = False
    wants_host: bool = False       # the panel adds `host`: the generator that spawns the node picked
    explain: object = None         # fn(values) -> (sentence, tooltip): the form's live words, or None


_SPAWNS = Param("spawns", "It spawns", "spawns", (), "Weenies it makes, added from the picker above")

# A generator's basics, asked by every template that makes one that spawns by itself. One that
# waits for a signal is not asked: it keeps RegenerationInterval 0 and its counts at 0 (his),
# and a GeneratorInitialDelay does nothing for it: with interval 0 the delay schedules a
# regeneration that never comes (WorldObject_Generators.cs:483-487, `wiring._on_demand`).
# The delay is not the first spawn's: started as its landblock loads, a generator has no
# RegenerationTimestamp yet and the delay schedules "now"; it puts off the making only when
# the generator is started again, by an event restarting it (fork aadedb3,
# WorldObject_Generators.cs:483-504, 644-645; WorldObject_Properties.cs:2367-2371). So
# `with_basics` warns of a delay on a generator with interval 0, and the Problems page
# says it of an event generator (`wiring.DELAY_STOPS`).
_BASICS = [
    Param("first_delay", "First spawn delayed by (seconds)", "decimal", 0.0,
          "GeneratorInitialDelay (float 121): how long it waits to make anything when it is started "
          "again - an event restarting it. Not its first spawn as its landblock loads, which comes at "
          "once whatever this says. With a RegenerationInterval of 0 a delay stops it making anything "
          "at all. 0 for no wait"),
    Param("alive", "Most alive at once (0: as its rows want)", "number", 0,
          "MaxGeneratedObjects (int 81): how many of its things may be in the world together"),
    Param("at_start", "Made when it starts (0: as its rows want)", "number", 0,
          "InitGeneratedObjects (int 82): how many it makes as it starts"),
]


def with_basics(fn):
    """A template that makes one generator, given its basics too (`_BASICS`): set on the
    Generic generator it made, after its rows fitted the counts, and said."""
    def run(d, at, first_delay=0.0, alive=0, at_start=0, **values):
        before = set(d.new)
        said = fn(d, at, **values)
        first_delay = _seconds(first_delay, "The first spawn's delay", 0.0) if first_delay else 0.0
        alive, first = int(alive or 0), int(at_start or 0)
        if alive < 0 or first < 0:
            raise ValueError("The most alive and how many it starts with are 0 or more.")
        for wcid in sorted(set(d.new) - before):
            w = d.weenies[wcid]
            if w.type != GENERIC or wcid in d.stubs:
                continue
            mx, init = D.counts_of(w)
            if alive or first:
                mx, init = alive or mx, first or init
                if alive and init > alive and not first:
                    init = alive
                mx = max(mx, init)       # as the server would (WorldObject_Generators.cs:56-68)
                D.set_prop(w, D.INT, M.MAX_GENERATED, mx)
                D.set_prop(w, D.INT, M.INIT_GENERATED, init)
                said = said + [f"{d.label(wcid)} holds at most {mx} at once and makes {init} as it "
                               f"starts (MaxGeneratedObjects, InitGeneratedObjects)."]
            if first_delay:
                D.set_prop(w, D.FLOAT, _PF["GeneratorInitialDelay"], float(first_delay))
                said = said + [f"{d.label(wcid)} waits {first_delay:g} seconds before it makes anything "
                               f"when it is started again, as an event restarts it; not as its landblock "
                               f"loads, when it starts at once (GeneratorInitialDelay)."]
                if not D.get_prop(w, D.FLOAT, M.REGEN_INTERVAL):
                    said = said + [f"Careful: {d.label(wcid)} has no RegenerationInterval (0), and with a "
                                   f"delay a generator whose interval is 0 never makes anything: the delay "
                                   f"puts off a regeneration it never gets (WorldObject_Generators.cs:483-487, "
                                   f"Landblock.cs:756-757, 787-794). Set the delay to 0, or give it an interval."]
        return said
    run.__name__ = getattr(fn, "__name__", "run")
    run.__doc__ = fn.__doc__
    return run
_RADIUS = Param("radius", "Hears within", "number", RADIUS, "HearLocalSignalsRadius (int 291)")

TEMPLATES = [
    Template("basic", "A basic generator",
             "A generator that makes what it spawns as soon as it is in the world, and tops it up "
             "every so often.", with_basics(basic_generator),
             [Param("name", "Name", "text", "New Generator"), _SPAWNS,
              Param("regen", "Makes again every (seconds)", "decimal", 60.0,
                    "RegenerationInterval (float 41); 0: it makes nothing at all until a Generate emote "
                    "or an activation tells it to")] + _BASICS),
    Template("event", "An event generator",
             "A generator that runs only while a server event is on.", with_basics(event_generator),
             [Param("name", "Name", "text", "New Event Generator"),
              Param("event", "Event", "event", "", "GeneratorEvent (string 34)"), _SPAWNS,
              Param("regen", "Makes again every (seconds)", "decimal", 0.0,
                    "RegenerationInterval (float 41); 0: makes them once, within about 10 seconds of the event starting"),
              Param("end", "When the event stops, what it made is", "choice", "Destroy",
                    "GeneratorEndDestructionType (int 145)", ("Destroy", "Kill", "Nothing")),
              Param("event_file", "A new event: write its file too", "check", True,
                    "Writes the event's own SQL file with the draft when the folders read have none for "
                    "it. Untick for an event the server already has"),
              Param("event_state", "The event when the server starts", "choice", "Off", "",
                    ("Off", "On"))] + _BASICS),
    Template("signal", "A signal generator",
             "A generator that makes what it spawns only when it hears a signal, and can be stopped "
             "by another.", signal_generator,
             [Param("name", "Name", "text", "New Signal Generator"),
              Param("signal", "Starts on hearing", "signal", ""),
              Param("stop_signal", "Stops on hearing (optional)", "signal", ""), _SPAWNS, _RADIUS]),
    Template("deaths", "Wait for these to die, then signal",
             "Each child picked signals its death; a building block sends one signal when every one made has died.",
             wait_for_deaths,
             [Param("children", "Children to wait for", "children", ()),
              Param("done_signal", "Then send", "signal", ""),
              Param("controller", "Building block (a Creature)", "controller", None,
                    "A Creature weenie in this folder that counts the deaths"),
              Param("new_name", "Make it a new copy named (optional)", "text", "",
                    "Left empty, the building block picked is given the sets itself"),
              Param("reset_signal", "Forget the deaths on hearing (optional)", "signal", "",
                    "The signal the encounter's reset sends: deaths counted before it no longer count"),
              _RADIUS],
             needs_node=True),
    Template("chain", "A chain of generators",
             "Generators in a row, each made by the one before when a signal is heard.", chain,
             [Param("name", "Names start with", "text", "Stage"),
              Param("signal", "Moves on when it hears", "signal", ""),
              Param("count", "How many", "number", 3), _RADIUS]),
    Template("player", "A player check",
             "A checker that sees players and a generator that keeps it coming; when nobody has been "
             "seen for a few heartbeats it sends one signal and goes.", player_check,
             [Param("stem", "Name", "text", "Player Check",
                    "The checker takes this name, the generator this name and \"Gen\""),
              Param("seen_signal", "Sends when it sees a player", "signal", "PlayerCheckSeen",
                    "Left empty: the name in CamelCase and \"Seen\""),
              Param("gone_signal", "Sends when nobody is left", "signal", "",
                    "The room's clean-up signal: everything that should go when the players leave hears it"),
              Param("sight", "Sees players within", "decimal", 25.0, "VisualAwarenessRange (float 31)"),
              Param("beats", "Heartbeats with no player before it gives up", "number", 2,
                    "InqMyQuestSolves' min on the generator's \"Timer\" count"),
              Param("beat_seconds", "Heartbeat every (seconds)", "decimal", 5.0,
                    "HeartbeatInterval (float 1) of the generator"),
              Param("events", "Events to stop when it gives up (optional)", "events", (),
                    "StopEvent for each: tick the folder's events, or type names separated by commas"),
              Param("three_times", "Send the signal three times", "check", True,
                    "A weenie busy running another emote when a signal comes does not hear it: three "
                    "times, a second apart, makes it far less likely to be missed")],
             needs_node=True),
    Template("start", "Start it on a signal",
             "The generator picked makes nothing until it hears a signal, then makes what its rows say.",
             start_on_signal, [Param("signal", "Starts on hearing", "signal", ""), _RADIUS], needs_node=True),
    Template("stop", "Stop it on a signal",
             "The weenie picked deletes itself, and what it made, when it hears a signal.",
             stop_on_signal, [Param("signal", "Stops on hearing", "signal", ""), _RADIUS], needs_node=True),
    Template("ondeath", "When it dies, spawn…",
             "The creature picked signals its death, and a new generator that hears it makes what you list.",
             on_death_spawn,
             [Param("signal", "Its death sends (optional)", "signal", "",
                    "Left empty: the creature's name in CamelCase and \"Dead\""),
              Param("name", "Name of the new generator (optional)", "text", "",
                    "Left empty: the creature's name and \"Death Gen\""), _SPAWNS, _RADIUS],
             needs_node=True, wants_host=True),
    Template("placeholder", "A placeholder for a weenie not made yet",
             "A stub weenie the server loads, with the next free WCID, to be saved over later.",
             placeholder,
             [Param("name", "Name the real weenie will have", "text", ""),
              Param("kind", "It will be", "choice", "creature", "", STUB_KINDS),
              Param("count", "How many", "number", 1)], needs_node=True),
]

_SIG = Param("signal", "On hearing", "signal", "", "The signal's name: CamelCase, no spaces")
_DEATH_SIG = Param("signal", "Its death sends (optional)", "signal", "",
                   "Left empty: the creature's name in CamelCase and \"Dead\"")
_EVENT = Param("event", "Event", "event", "", "The server event's name")
_TEXT = Param("text", "It says", "text", "", "Shown to players who can see it (LocalBroadcast)")
_NODES = Param("nodes", "Boxes", "nodes", ())
# asked by the "say" steps' form only on a weenie hidden with Visibility not the builder's own (`unseen.warning`)
SHOW = Param("show", U.SHOW_LABEL, "check", False, U.SHOW_TIP)
TEMPLATES += [
    Template("child", "A creature or an item", "A weenie under the box: found by WCID or name, or a "
             "placeholder when it is not made yet.", add_child,
             [Param("how", "How it comes", "choice", SPAWN, "", (SPAWN, DROP)),
              Param("wcid", "WCID", "wcid", None), Param("name", "Placeholder's name", "text", ""),
              Param("kind", "It will be", "choice", "creature", "", STUB_KINDS),
              Param("count", "How many", "number", 1)]),
    Template("death_spawn", "When it dies, a creature comes", "The creature signals its death, and a new "
             "generator that hears it makes the one picked.", death_spawn,
             [_DEATH_SIG, Param("wcid", "WCID", "wcid", None), Param("name", "Placeholder's name", "text", ""),
              Param("kind", "It will be", "choice", "creature", "", STUB_KINDS),
              Param("count", "How many", "number", 1)], needs_node=True, wants_host=True),
    Template("count_deaths", "When these die, send a signal", COUNTER_HOW + " " + COUNT_BLURB, count_deaths,
             [Param("name", "Building block's name", "text", "Death Counter"),
              Param("done_signal", "When all have died, send", "signal", ""),
              Param("reset_signal", "Forget the deaths on hearing (optional)", "signal", "",
                    "The signal the encounter's reset sends: deaths counted before it no longer count"),
              Param("children", "Creatures to wait for", "nodes", ())], needs_node=True),
    Template("count_these", "Change the creatures it counts", "A deaths counter counts the deaths of the "
             "creatures ticked, with the signals it was made with: those newly ticked are added, those "
             "unticked are no longer counted.", count_these,
             [Param("children", "Creatures to wait for", "nodes", ())], needs_node=True),
    Template("delete_these", "On hearing a signal, delete these", "Each box ticked deletes itself, and "
             "what it made, on hearing the signal.", delete_these, [_SIG, _NODES]),
    Template("hear_pass", "On hearing a signal, pass it on", "It sends another signal when it hears one.",
             hear_pass_on, [_SIG, Param("send", "Then send", "signal", "")], needs_node=True),
    Template("hear_say", "On hearing a signal, say something", "Players who can see it are told a line.",
             hear_say, [_SIG, _TEXT, SHOW], needs_node=True),
    Template("hear_effect", "On hearing a signal, play an effect", "It plays one of ACE's PlayScript "
             "effects on itself.", hear_effect,
             [_SIG, Param("script", "Effect", "choice", "Explode", "PhysScript: ACE's PlayScript, by name",
                          tuple(n for n, v in PLAY_SCRIPTS.items() if v))], needs_node=True),
    Template("hear_start_event", "On hearing a signal, start an event", "It starts a server event.",
             hear_start_event, [_SIG, _EVENT], needs_node=True),
    Template("hear_stop_event", "On hearing a signal, stop an event", "It stops a server event.",
             hear_stop_event, [_SIG, _EVENT], needs_node=True),
    Template("hear_open", "On hearing a signal, open", "The door opens itself.", hear_open, [_SIG],
             needs_node=True),
    Template("death_send", "When it dies, send a signal", "The creature sends a signal as it dies.",
             death_send, [_DEATH_SIG], needs_node=True),
    Template("death_delete", "When it dies, delete these", "The creature signals its death, and each box "
             "ticked deletes itself on hearing it.", death_delete, [_DEATH_SIG, _NODES], needs_node=True),
    Template("death_start", "When it dies, start these generators", "The creature signals its death, and "
             "each generator ticked makes its rows on hearing it.", death_start, [_DEATH_SIG, _NODES],
             needs_node=True),
    Template("death_say", "When it dies, say something", "Players who can see it are told a line.",
             death_say, [_TEXT, SHOW], needs_node=True),
    Template("death_stop_event", "When it dies, stop an event", "Its death stops a server event.",
             death_stop_event, [_EVENT], needs_node=True),
    Template("death_generate", "When it dies, spawn its own rows", "Its death makes one more pass over its "
             "own spawn rows.", death_generate, [], needs_node=True),
    Template("death_activate", "When it dies, activate what it is linked to", "Its death activates the "
             "door it is linked under, or the generator that made it.", death_activate, [], needs_node=True),
    Template("show_lines", U.MENU, "Visibility is taken off and it is drawn at a hundredth of its size, UiHidden, "
             "so players see the lines it says.", U.show_lines, [], needs_node=True),
]
_SIGHT = "VisualAwarenessRange (float 31), times the server's mob_awareness_range"
TEMPLATES += [
    Template("arrival", "Starts when a player arrives",
             "A checker that sees players and a generator that keeps one standing: the first player to come "
             "near sends one signal, once, until another signal arms it again.", arrival_start,
             [Param("stem", "Name", "text", "Room Start",
                    "The checker takes this name, the generator this name and \"Gen\""),
              Param("signal", "The signal it sends to start", "signal", "",
                    "Give this signal to what should start when the first player arrives"),
              Param("off_signal", "The off signal that arms it again", "signal", "",
                    "Sent by what ends the room: after it, the next player to arrive starts the room again"),
              Param("text", "Tell players nearby (optional)", "text", "",
                    "A line shown to players near it as the room starts (LocalBroadcast); the generator is "
                    "then drawn tiny, not hidden by Visibility"),
              Param("sight", "Sees players within", "decimal", ARRIVAL_SIGHT, _SIGHT)]),
    Template("count_players", "Counts the players in an area",
             "Counters scattered round a generator: each player who comes near is marked once and one "
             "\"plus one\" signal is sent for each.", count_players,
             [Param("stem", "Name", "text", "Player Counter",
                    "The counter takes this name, the generator this name and \"Gen\""),
              Param("mark", "The mark put on each player counted", "text", "",
                    "A quest name stamped on the character (StampQuest): CamelCase, no spaces. A player who "
                    "has it is not counted again"),
              Param("plus_signal", "The \"plus one\" signal", "signal", "", "Sent once for each player counted"),
              Param("counters", "How many counters", "number", COUNTERS,
                    "MaxGeneratedObjects: at least as many as the players to count at once"),
              Param("radius", "Scattered within", "decimal", COUNT_RADIUS, "GeneratorRadius (float 43)"),
              Param("sight", "A counter sees players within (0: ACE's 18)", "decimal", 0.0, _SIGHT)]),
    Template("count_starts", "Starts an event by player count",
             "A building block that counts \"plus one\" signals and, on each, starts the event of the band the "
             "count is in: as players are counted each band's event starts in turn, the lower ones first.",
             count_starts,
             [Param("name", "Building block's name", "text", "Event Starter"),
              Param("plus_signal", "Counts on hearing", "signal", "", "The \"plus one\" signal the counters send"),
              Param("bands", "Player counts and the event each starts", "text", "",
                    "As in: 0-5 SmallEvent, 6-10 MidEvent, 11-18 BigEvent - any number of bands, each a "
                    "from-to and the event it starts"),
              Param("shared_event", "An event every band starts (optional)", "event", "",
                    "Started with whichever band's event is started"),
              Param("stops", "Each band also stops these events (optional)", "text", "",
                    "As in: 4-6: OldEvent OtherEvent; 7-10: OldEvent - the band by the count it begins at, "
                    "then the events it stops, before it starts its own. Empty: nothing is stopped"),
              Param("reset_signal", "Forget the count on hearing (optional)", "signal", ""),
              Param("event_files", "Write the files of events that have none", "check", True,
                    "Each band's event gets its own SQL file with the draft, Off until started, unless the "
                    "folders read already have one")], needs_node=True),
    Template("new_event", "A new event",
             "The event's own SQL file, written with the draft: Off until something starts it.", new_event,
             [Param("event", "The new event's name", "text", "", "CamelCase, no spaces"),
              Param("state", "When the server starts it is", "choice", "Off",
                    "Off: started by StartEvent. On: running from the start", ("Off", "On"))]),
]
_WCID = [Param("wcid", "WCID", "wcid", None), Param("name", "Placeholder's name", "text", ""),
         Param("kind", "It will be", "choice", "creature", "", STUB_KINDS)]
_GEN_NAME = Param("gen_name", "Generator's name (optional)", "text", "", "Left empty: named for what it makes")
TEMPLATES += [
    Template("camp", "A camp", "It makes the creature picked at once and keeps that many alive, making each "
             "again some seconds after it is destroyed.", with_basics(camp),
             _WCID + [Param("count", "How many alive", "number", 1), _GEN_NAME,
                      Param("delay", "Seconds before one destroyed is made again", "decimal", 60.0,
                            "The row's delay: the wait starts again with each one destroyed")]
             + _BASICS),
    Template("one_shot", "Once only", "It makes the creature picked once, as soon as it is in the world, and "
             "never again until its landblock loads again: a death frees its row, which then waits about 31 "
             "years (its delay).", with_basics(one_shot),
             _WCID + [Param("count", "How many", "number", 1), _GEN_NAME] + _BASICS),
    Template("pick_one", "One of several, by chance", "It keeps one thing alive, chosen by one roll from the "
             "weenies listed, each with its share.", pick_one,
             [Param("name", "Name", "text", "Pick One Gen"),
              Param("choices", "WCIDs and their shares", "text", "",
                    "As in: 1461 50, 7 30, 23 20 - each one's chance is its share of the total (50%, 30%, "
                    "20%); the rows are written as the rising ladder ACE rolls against"),
              Param("regen", "Rolls again every (seconds)", "decimal", 60.0, "RegenerationInterval (float 41)")]),
    Template("boss_adds", "A boss with adds", "The creature picked is spawned by the box, and itself spawns "
             "others while it lives, topped up every so often.", boss_adds,
             _WCID + [Param("count", "How many bosses", "number", 1),
                      Param("adds_wcid", "WCID of what it spawns", "number", 0,
                            "A weenie in the folder, or one of Base ACE's"),
                      Param("adds", "How many of them", "number", 2),
                      Param("every", "Tops them up every (seconds)", "decimal", CREATURE_REGEN,
                            "The boss's RegenerationInterval (float 41)")]),
    Template("reward", "A reward that appears on a signal", "It makes the item picked when it hears a signal "
             "and, after a time, removes it and itself.", reward,
             _WCID + [Param("count", "How many", "number", 1), _GEN_NAME,
                      Param("signal", "Appears on hearing", "signal", ""),
                      Param("seconds", "Gone after (seconds)", "decimal", 60.0,
                            "The delay of the DeleteSelf that follows Generate")]),
]


# ---- "Starts or stops an AoE" -----------------------
#
# "we should add a controller that starts an AoE that we've built in the AoE hoit spots
# generator", triggered by "any of the things we alrdy use", that "should be able to stop
# running pattern". A pattern of the AoE Hot Spots Generators page starts when its building
# block hears its start signal, and stops when its run hears `<Name>Stop` (`patterns.py`,
# "Start, stop, again"). This block is one small unseen weenie that, on hearing the signal
# picked, sends the pattern's own start or stop signal. Read in ACE (fork aadedb3,
# `Source/ACE.Server/`): a LocalSignal is heard by every object of the sender's landblock but
# the sender, that hears signals, within its own HearLocalSignalsRadius of the sender
# (`Entity/Landblock.cs:985-999`, `WorldObjects/Managers/EmoteManager.cs:854-860`), and the
# hearer runs its ReceiveLocalSignal set of that name (`EmoteManager.cs:2055-2058`). So the
# pattern must be on the same landblock as this block, within the pattern's own hearing
# (70 m as the page writes it), and this block on the same landblock as what it listens to,
# within its own radius. Why a weenie of its own and not a line added to the box picked: a
# sender never hears its own signal (`Landblock.cs:991`), so the box cannot relay a signal it
# sends itself; a deaths counter's done set holds one LocalSignal, which is how it is read back
# (`counter_reading`); and a block of its own can be flagged while its pattern is not picked
# (`needs.py`) and taken out as one box. A pattern written before patterns could be stopped is
# started the same way, by its start signal; it has no stop signal, so stopping it is refused.

AOE_START, AOE_STOP = "Start it", "Stop it"
AOE_DETAIL = ("It is made by the box you add it to, or, added to a creature or a building block, by the generator "
              "above that box. It hears the signal only from things on its own landblock within 70 m of it, and the "
              "pattern hears it only on the same landblock within the pattern's own reach (70 m as the AoE hot spots "
              "tab writes it). On a creature, its death signal is offered: the creature is given it if it "
              "has none. On a deaths counter, the signal it sends when every death is counted is offered.")


def aoe_signal(f, start):
    """The signal a pattern found (`patterns.Found`) starts or stops on; ValueError with why
    when it has none."""
    if start:
        if not f.start:
            raise ValueError(f"{f.name} is started by the boss that makes it, not by a signal: it cannot be "
                             f"started from here.")
        return f.start
    if not f.stop:
        raise ValueError(f"{f.name} was written before patterns could be stopped, so it hears no stop signal. "
                         f"Write it again on the AoE hot spots tab, under another name, to stop it "
                         f"from here.")
    return f.stop


def aoe_default_signal(d, at):
    """What the block offers to listen to, at the box picked: a creature's death signal (not
    a building block's: a Creature too), else the first signal the box sends - for a deaths
    counter, the one it sends when every death is counted, its only one."""
    if at is None:
        return ""
    try:
        w = d.peek(int(at))
    except (ValueError, OSError, KeyError):
        return ""
    if w.type in CREATURE_TYPES and D.get_prop(w, D.STRING, D.TEMPLATE) != D.LABELS[CONTROLS]:
        return death_signal(d, at)
    p = d.applied().part(int(at))
    return next((u.name for u in (p.sends if p is not None else ()) if str(u.name or "").strip()), "")


def _aoe_set(d, w, start, pattern, sig):
    """The block's one set: on hearing `sig`, send the pattern's start or stop signal."""
    from . import patterns as PT
    f = PT.find(d.applied(), pattern)
    if f is None:
        raise ValueError(f"There is no pattern named \"{pattern}\" in this project: make it on the AoE hot spots "
                         f"tab and write its files first.")
    send = aoe_signal(f, start)
    if M.signal_key(send) == M.signal_key(sig):
        raise ValueError(f"It would hear \"{sig}\" and send the same signal: pick another signal to listen to.")
    if w is not None:
        D.add_actions(w, RECEIVE, sig, [D.action(0, LOCAL_SIGNAL, message=send)])
    return f, send


def aoe(d, at, pattern="", action=AOE_START, signal="", radius=RADIUS, host=None):
    """"Starts or stops an AoE": a new unseen building block, made by the box `at` (or by
    `host`, the generator above, for a creature or a building block), that on hearing
    `signal` sends the start or the stop signal of the project's pattern named `pattern`
    (`patterns.found`). Without a pattern - a stand-in, `needs.py` - it is made hearing
    nothing yet, and flagged."""
    from . import needs as NE
    if action not in (AOE_START, AOE_STOP):
        raise ValueError(f"Choose \"{AOE_START}\" or \"{AOE_STOP}\".")
    start = action == AOE_START
    sig = check_name("signal", signal)
    known = str(pattern or "").strip() and not NE.is_token(pattern)
    said = []
    if at is not None and d.editable(at) and d.peek(at).type in CREATURE_TYPES and not NE.is_token(sig) and \
            D.get_prop(d.peek(at), D.STRING, D.TEMPLATE) != D.LABELS[CONTROLS] and \
            M.signal_key(sig) == M.signal_key(death_signal(d, at)):
        said += death_send(d, at, sig)
    what = str(pattern).strip() if known else "AoE"
    w = controller(d, f"{what} {'Starter' if start else 'Stopper'}")     # the deaths counter's form
    hear(d, w, radius, new=True)
    said.append(f"A new building block {d.label(w.class_id)}: a Creature nobody sees or can attack, as Base ACE's "
                f"own building blocks are.")
    if known:
        f, send = _aoe_set(d, w, start, pattern, sig)
        said.append(f"On hearing \"{sig}\" within {int(radius)} m of it, it sends \"{send}\" (LocalSignal), "
                    f"which {'starts' if start else 'stops'} the pattern {f.name}. The pattern's building block "
                    f"must stand on the same landblock, within {int(radius)} m of it.")
    where = at if at is not None and d.peek(at).type not in CREATURE_TYPES else host
    said += _attach(d, where, w)
    return said


def waves(d, at, **values):
    """Waves with a coordinator (`waves.py`)."""
    from . import waves as W
    return W.build(d, at, **values)


TEMPLATES += [
    Template("waves", "Waves with a coordinator",
             "Waves that come one after another: a coordinator sends each wave's signal when every creature "
             "of the wave before is dead, then a finished signal.", waves,
             [Param("name", "Name", "text", "Arena Waves",
                    "The holder takes this name; the coordinator this name and \"Coordinator\", the waves "
                    "this name and \"Wave 1\", \"Wave 2\"…; the signals are made from it in CamelCase"),
              Param("waves", "How many waves", "number", 3),
              Param("start_signal", "Starts on hearing", "signal", "", "The signal that starts wave 1"),
              Param("finished_signal", "When the last wave is dead, send", "signal", ""),
              Param("destruct_signal", "Self-destruct on hearing (optional)", "signal", "",
                    "Every wave generator, what it made and the coordinator delete themselves"),
              Param("delay", "Seconds before a wave appears", "decimal", 5.0,
                    "The delay of the wave generator's Generate, as the Colosseum's: a creature made while the "
                    "coordinator is still sending would not be heard"),
              Param("radius", "Hears within", "number", 40,
                    "HearLocalSignalsRadius (int 291) of the coordinator and the waves: every creature must die "
                    "within it of the coordinator")]),
]
TEMPLATES += [
    Template("stopgap", "Stopgap (event timer)",
             "An event's timer: while the event is on, a stopgap stops the events listed after a time, then "
             "its own event, which ends it. Finishing early is stopping its event.", stopgap,
             [Param("name", "Name", "text", "Stopgap",
                    "The stopgap takes this name; its event generator this name and \"Gen\", the keep-alive "
                    "holder this name and \"Keep Alive\""),
              Param("event", "Its own event", "event", "",
                    "GeneratorEvent (string 34) of its generator: the stopgap exists while this is on, and "
                    "stops it last"),
              Param("event_file", "Write its file too, if it is a new event", "check", True,
                    "Writes the event's own SQL file with the draft when the folders read have none for it"),
              Param("seconds", "Runs for (seconds)", "decimal", 5400.0,
                    "The delay of the first StopEvent in its HeartBeat set: 5400 is an hour and a half"),
              Param("stops", "Then stops these events, in order", "events", (),
                    "StopEvent for each, 2 seconds apart with a bow or a point between"),
              Param("keep_alive", "Keep the landblock loaded", "check", True,
                    "ACE's Landblock KeepAlive (80007) under a holder that goes with the event; untick for a "
                    "place that is always loaded"),
              Param("margin", "Loaded for this many seconds more, at most", "decimal", 60.0,
                    "Added to the whole timeline for the holder's Lifespan (int 267): a backstop only")],
             explain=stopgap_explain),
]
TEMPLATES += [
    Template("aoe", "Starts or stops an AoE",
             "A building block that starts or stops a pattern of the AoE hot spots tab when it hears a "
             "signal: a deaths counter's, a creature's death, or any other.", aoe,
             [Param("pattern", "The pattern", "pattern", "",
                    "One of the project's patterns, made on the AoE hot spots tab"),
              Param("action", "It", "radio", AOE_START, "", (AOE_START, AOE_STOP),
                    "Start: it runs as the page set it. Stop: everything it made goes at once, and it can be "
                    "started again."),
              Param("signal", "When it hears", "signal", "",
                    "The signal that sets it off: CamelCase, no spaces. Offered: what the box you add it to sends"),
              _RADIUS], needs_node=True, wants_host=True),
]


# ---- three building blocks that police a place ----------
#
# A summon remover, a booter of players without a stamp, and a clearer of a player's own rare
# spells. The first two are the creature that was tried on a server on Nov 24 (test weenies
# 30300300 and 30300301): ACE's own Gauntlet booter 87862 with no spell book, no damage on any body
# part, its Template dropped and its TargetingTactic Random (1). The clearer is a hot spot (below,
# "the rare spell clearer as a hot spot"); a project's clearer made as the creature before it is
# still read and drawn as before (`canvas.police_words`).
# Read in ACE (fork `aadedb3`, `Source/ACE.Server/`):
#
# * It wakes as a monster does - a player within its VisualAwarenessRange (float 31) when the
#   player moves (`Player_Monster.cs:17-31`), or 0.75 seconds after it is made with the nearest
#   creature in sight, pets included (`WorldObjects/Monster_Awareness.cs:337-371`) - and waking runs
#   its NewEnemy set with that target (`Monster_Awareness.cs:29-35`, `Managers/EmoteManager.cs:1970-1973`),
#   as does every change of target after (`Monster_Awareness.cs:225-226`): about every 5 seconds
#   when more than one creature is in sight. A pet cannot wake one nobody can attack
#   (`Pet_Monster.cs:34`), nor is a player who is not attackable, teleporting or hidden seen
#   (`Player_Monster.cs:19`, `Monster_Awareness.cs:353`). So it acts when it first sees someone and each time it turns
#   to another, not continuously: a player alone near it is met once until he leaves and comes back.
# * The summon remover: InqIntStat reads the target's own property; an unset one is 0, and only a
#   TestNoQuality set of the same name would take an unset one elsewhere (`EmoteManager.cs:553-567,
#   1743`). So "Lifespan (int 267) from 1" passes for a combat pet, which carries one, and never for
#   a player, who has none; on success DecrementIntStat takes 100,000 off it, with no roll
#   (`:288-301`), and the pet is deleted at its next heartbeat (`WorldObject_Tick.cs:103-104, 209-219`).
#   A Lifespan cut on a player would delete the player at his heartbeat in the same way: so the cut
#   is written only inside the test's TestSuccess set, no TestNoQuality set of that name is ever
#   written, and the Problems tab names any weenie where that does not hold (`wiring._lifespan`).
# * The booter: InqQuestSolves passes when the player's count of solves of the quest named is at
#   least the action's min (`EmoteManager.cs:667-675`, `Managers/QuestManager.cs:507-522`), so one
#   stamp is enough however the quest's own timer stands (InqQuest, which the test weenie used,
#   passes only while the quest cannot be solved again, `EmoteManager.cs:618-631`: it sent a
#   stamped player away). Its QuestFailure set casts 2046 "Portal to Teth" with CastSpellInstant
#   (`:223-236`): a PortalSending spell, which sends a player at once and not one in a PK fight
#   (`WorldObject_Magic.cs:1315-1337`), and only fakes a teleport for a creature (`:1338-1346`).
PLACE_TT = ENUMS["TargetingTactic"]["Random"]        # 1: as tried; 87862 has Random | TopDamager
POLICE_SIGHT = 115.0                                 # 87862's VisualAwarenessRange, as tried
POLICE_INTS = [("ItemType", 16), ("CreatureType", 31), ("ItemsCapacity", -1), ("ContainersCapacity", -1),
               ("ItemUseable", 32), ("Level", 275), ("ArmorType", 0), ("CombatMode", 2),
               ("TargetingTactic", PLACE_TT), ("PhysicsState", 6292504), ("RadarBlipColor", 8),
               ("AiAllowedCombatStyle", 131), ("ShowableOnRadar", 4), ("PlayerKillerStatus", 16)]
POLICE_BOOLS = [("Stuck", True), ("AiUsesMana", False), ("IgnoreCollisions", True), ("ReportCollisions", True),
                ("Ethereal", True), ("GravityStatus", True), ("Visibility", True), ("Attackable", False),
                ("ReportCollisionsAsEnvironment", True), ("AllowEdgeSlide", True), ("NeverFailCasting", True),
                ("AiImmobile", True), ("NpcInteractsSilently", True)]
POLICE_FLOATS = [("HeartbeatInterval", 5), ("HeartbeatTimestamp", 0), ("HealthRate", 30), ("StaminaRate", 25),
                 ("ManaRate", 1), ("Shade", 0.5), ("ArmorModVsSlash", 1.05), ("ArmorModVsPierce", 1),
                 ("ArmorModVsBludgeon", 1.05), ("ArmorModVsCold", 0.95), ("ArmorModVsFire", 1.05),
                 ("ArmorModVsAcid", 0.75), ("ArmorModVsElectric", 1), ("PowerupTime", 1), ("ChargeSpeed", 1),
                 ("DefaultScale", 1.5), ("UseRadius", 3), ("ResistSlash", 0.75), ("ResistPierce", 0.75),
                 ("ResistBludgeon", 0.75), ("ResistFire", 0.8), ("ResistCold", 0.65), ("ResistAcid", 0.9),
                 ("ResistElectric", 0.35), ("ResistHealthBoost", 1), ("ResistStaminaDrain", 1),
                 ("ResistStaminaBoost", 1), ("ResistManaDrain", 1), ("ResistManaBoost", 1),
                 ("ObviousRadarRange", 10), ("ResistHealthDrain", 1)]
POLICE_DIDS = [("Setup", 0x02000001), ("MotionTable", 0x09000001), ("SoundTable", 0x20000001),
               ("PaletteBase", 0x0400007E), ("Icon", 0x06000FF1)]
POLICE_ATTRIBUTES = [(1, 240), (2, 200), (3, 250), (4, 200), (5, 290), (6, 290)]
POLICE_VITALS = [(1, 196, 296), (3, 196, 396), (5, 196, 486)]
POLICE_SKILLS = [(6, 2, 1), (7, 2, 1), (13, 2, 1)]       # (skill, trained 2, level): 87862's
_POLICE_BODY = [(0, 1, 0.33, 0, 0), (1, 2, 0.44, 0.17, 0), (2, 3, 0, 0.17, 0), (3, 1, 0.23, 0.03, 0),
                (4, 2, 0, 0.3, 0), (5, 2, 0, 0.2, 0), (6, 3, 0, 0.13, 0.18), (7, 3, 0, 0, 0.6),
                (8, 3, 0, 0, 0.22)]                     # (key, b_h, high, middle, low): 87862's, no damage

GOTO, GOTO_SET = _ET["Goto"], _CAT["GotoSet"]
INQ_INT, DEC_INT = _ET["InqIntStat"], _ET["DecrementIntStat"]
INQ_SOLVES, CAST_NOW = _ET["InqQuestSolves"], _ET["CastSpellInstant"]
TEST_SUCCESS, TEST_NO_QUALITY = _CAT["TestSuccess"], _CAT["TestNoQuality"]
LIFESPAN_MAX, LIFESPAN_CUT = 999999, 100000              # the test's range and cut, as tried
SUMMON_TEST = "IsSummon"
PORTAL_TO_TETH, NULLIFY_RARES = 2046, 5582
REMOVE_SET, BOOT_SET = "RemoveSummon", "BootUnstamped"

POLICE_WHEN = ("It acts when it first sees someone, and again each time it turns to another (about every 5 seconds "
               "with several near it); a player alone near it is met once, until he leaves and comes back.")
SUMMON_HOW = ("A building block nobody sees or can attack. It removes players' summoned combat pets near it: a pet has "
              "a lifespan and a player has none, so it cuts a pet's lifespan to nothing and the pet is gone within "
              "about 5 seconds. Players are never touched.")
BOOT_HOW = ("A building block nobody sees or can attack. A player near it who has never been given the stamp named "
            "below is sent away with the spell Portal to Teth, which drops him inside Fort Tethana from high up. A "
            "player with the stamp is left alone.")
_SIGHT_PARAM = Param("sight", "Sees within (metres)", "decimal", POLICE_SIGHT,
                     "VisualAwarenessRange (float 31), times the server's mob_awareness_range. 115 is what was "
                     "tried in game")


def _police(d, name, sight):
    """The tried creature (section comment), named `name`, seeing within `sight`."""
    sight = float(sight)
    if sight <= 0:
        raise ValueError("How far it sees must be above 0.")
    w = d.new_weenie(_stem(name, "building block"), CREATURE, kind=CONTROLS)
    oid = w.class_id
    for table, owner, values in ((D.INT, _PI, POLICE_INTS), (D.BOOL, _PB, POLICE_BOOLS),
                                 (D.FLOAT, _PF, POLICE_FLOATS + [("VisualAwarenessRange", sight)]),
                                 (D.DID, _PD, POLICE_DIDS)):
        for n, v in values:
            D.set_prop(w, table, owner[n], v)
    w.tables["weenie_properties_attribute"] = [
        {"object_Id": oid, "type": t, "init_Level": v, "level_From_C_P": 0, "c_P_Spent": 0}
        for t, v in POLICE_ATTRIBUTES]
    w.tables["weenie_properties_attribute_2nd"] = [
        {"object_Id": oid, "type": t, "init_Level": v, "level_From_C_P": 0, "c_P_Spent": 0, "current_Level": c}
        for t, v, c in POLICE_VITALS]
    w.tables["weenie_properties_skill"] = [
        {"object_Id": oid, "type": t, "level_From_P_P": 0, "s_a_c": sac, "p_p": 0, "init_Level": lvl,
         "resistance_At_Last_Check": 0, "last_Used_Time": 0} for t, sac, lvl in POLICE_SKILLS]
    parts = []
    for key, bh, hi, mid, lo in _POLICE_BODY:
        r = {"object_Id": oid, "key": key, "d_Type": 4, "d_Val": 0, "d_Var": 0}
        for a in ("base_Armor", "armor_Vs_Slash", "armor_Vs_Pierce", "armor_Vs_Bludgeon", "armor_Vs_Cold",
                  "armor_Vs_Fire", "armor_Vs_Acid", "armor_Vs_Electric", "armor_Vs_Nether"):
            r[a] = 0
        r["b_h"] = bh
        for side in ("l_f", "r_f", "l_b", "r_b"):
            r["h_" + side], r["m_" + side], r["l_" + side] = hi, mid, lo
        parts.append(r)
    w.tables["weenie_properties_body_part"] = parts
    return w


def _police_place(d, at, w, host):
    """Made by the box, or by the generator above a creature or a building block."""
    where = host if at is None or d.peek(at).type in CREATURE_TYPES else at
    return _attach(d, where, w)


def _sees(sight):
    return (f"It sees players within {float(sight):g} m (VisualAwarenessRange, times the server's "
            f"mob_awareness_range), nobody sees it but an admin in /adminvision, nobody can attack it, and it "
            f"never moves.")


def summon_remover(d, at, name="Summon Remover", sight=POLICE_SIGHT, host=None):
    """A creature that cuts the Lifespan of a summoned pet it turns to (section comment)."""
    w = _police(d, name, sight)
    _set(w, NEW_ENEMY, None, [D.action(0, GOTO, message=REMOVE_SET)])
    _set(w, GOTO_SET, REMOVE_SET, [D.action(0, INQ_INT, stat=LIFESPAN, min=1, max=LIFESPAN_MAX,
                                            message=SUMMON_TEST)])
    _set(w, TEST_SUCCESS, SUMMON_TEST, [D.action(0, DEC_INT, stat=LIFESPAN, amount=LIFESPAN_CUT)])
    said = [f"A new building block {d.label(w.class_id)}: a Creature. " + _sees(sight),
            f"When it turns to something (NewEnemy), it asks whether that thing has a Lifespan (InqIntStat {LIFESPAN}, "
            f"from 1): a summoned combat pet has one, a player never does. Only then it takes {LIFESPAN_CUT:,} off "
            f"the Lifespan (DecrementIntStat), and the pet is deleted at its next heartbeat, within about 5 "
            f"seconds. " + POLICE_WHEN,
            "A pet cannot wake it: a player coming near does. A pet whose owner is sent away stays until its own "
            "time runs out. A pet that is not a combat pet is never one it turns to."]
    return said + _police_place(d, at, w, host)


def booter(d, at, name="Booter", stamp="", sight=POLICE_SIGHT, host=None):
    """A creature that sends away, with Portal to Teth, a player never stamped (section comment)."""
    stamp = check_name("stamp", stamp)
    w = _police(d, name, sight)
    _set(w, NEW_ENEMY, None, [D.action(0, GOTO, message=BOOT_SET)])
    _set(w, GOTO_SET, BOOT_SET, [D.action(0, INQ_SOLVES, message=stamp, min=1)])
    _set(w, QUEST_FAILURE, stamp, [D.action(0, CAST_NOW, spell_Id=PORTAL_TO_TETH)])
    said = [f"A new building block {d.label(w.class_id)}: a Creature. " + _sees(sight),
            f"When it turns to a player (NewEnemy), it asks how many times he has been stamped \"{stamp}\" "
            f"(InqQuestSolves, at least 1). Never: it casts Portal to Teth ({PORTAL_TO_TETH}) on him "
            f"(CastSpellInstant), which sends him into Fort Tethana from high up (a fall that can kill a low level "
            f"character). Stamped once or more, whatever the quest's own timer: nothing. "
            + POLICE_WHEN,
            f"A player in a PK fight is not sent (\"too recently\"). \"{stamp}\" is given by something else of yours: "
            f"a quest's stamp (StampQuest), an NPC or a pick-up."]
    return said + _police_place(d, at, w, host)


# ---- the rare spell clearer as a hot spot -------------
#
# His: "rebuild the block as a hot spot, let's make sure the quest stamp time limits out in 2.5 mins
# so if they pop a rare after the 3 min cooldown they get hit again". What it writes is the hot spot
# tried on a server on Nov 25 (test weenie 30300315, "Test Clearer Hot Spot Stamp", and its quest
# RareClearedRecently), only its name, WCID, class name and the quest's 150 seconds changed:
# `patterns.new_hot_spot` (ACE-World's 4997 copied) with Mana damage 0, a cycle of 1 second, unseen,
# Setup 0x02000BF5, given ItemSpellcraft 10000 and ActivationResponse Emote; its Activation set asks
# InqQuest of the stamp, and the QuestFailure set casts 5582 "Nullify All Rares" (CastSpellInstant)
# and stamps the quest; every delay 0, no QuestSuccess set. Read in ACE (fork `aadedb3`,
# `Source/ACE.Server/`):
#
# * A HotSpot keeps who touches it and, every HotspotCycleTime (at least 1 s, `Hotspot.cs:30-32`),
#   acts on each still touching (`:147-162`); Mana damage changes the vital by the Damage, 0 here, and
#   checks no Invincible (`:191-197`); unseen (Visibility) it plays no sound, and with an empty
#   ActivationTalk and nothing taken it says nothing (`:220-224`); ActivationResponse Emote runs its
#   Activation set on the creature touched (`:226-228`). In the tests a hot spot made on top of a player
#   standing still did nothing until he moved (nothing touched it until then), and went on every second
#   while he stood on it afterwards.
# * InqQuest is a success only while the quest cannot be solved again (`Managers/EmoteManager.cs:
#   621-634`, `Managers/QuestManager.cs:334-362`), so a player stamped less than 150 s ago is left alone
#   and any other gets the QuestFailure set: the cast, then StampQuest (`EmoteManager.cs:1584`,
#   `QuestManager.cs:266-276`). The 150 s are multiplied by the server's quest_mindelta_rate
#   (`QuestManager.cs:350-356`; 1 on his). A second timed rare is refused for 3 minutes in game, so a
#   rare used after that is cleared at the next touch.
# * CastSpellInstant casts at once, no motion (`EmoteManager.cs:223-236`), with the hot spot's own
#   ItemSpellcraft as its power (`WorldObject_Magic.cs:137-150, 333-366, 1398-1430`); the target may
#   resist, and in the tests one made immortal and one in god mode resisted. Spell 5582 dispels only
#   enchantments of power exactly 600, and none whose duration is -1 (an item's own,
#   `Managers/EnchantmentManager.cs:526-601`, 551 and 554). In game it removed Prodigal Willpower
#   (Lich's Pearl) and not Spectral Life Magic Mastery (Spectral Crystal of the Life Giver); in a real dat
#   the Spectral crystals' spells have power 250, as ordinary level VI spells do, so no dispel could
#   take them without taking ordinary buffs. In the
#   Base ACE library 73 timed rare gems cast a Prodigal spell and 12 a Spectral one (4 more, named
#   Spectral tinkering crystals, cast Gauntlet spells, not tried): the words name those two only.
# * It is placed, not spawned: a hot spot reaches a player roughly 5 to 7 m from its middle (touching
#   at 5.2 m, not at 7.3 m; the Setup's cylinder is 6.714 m across its radius), so a room may want
#   several, each a landblock instance placed in the Landblock editor from its "To place" list. It
#   starts a tree of its own and hangs under no box (`links.Step.alone`).
RARE_SETUP = 0x02000BF5                 # the touch shape tried
RARE_SPELLCRAFT = 10000                 # ItemSpellcraft, as tried
RARE_STAMP = "RareClearedRecently"      # the quest tried, shared: one cast in RARE_WAIT whichever he touches
RARE_WAIT = 150                         # his: 2.5 minutes, under the 3 minute wait between timed rares
ACTIVATION = _CAT["Activation"]                       # 8
RARE_REACH = "about 5 to 7 m"           # touching at 5.2 m, not at 7.3 m
CLEAR_HOW = ("A hot spot nobody sees. A player who touches it - within " + RARE_REACH + " of where it stands - "
             "has Nullify All Rares cast on him, at most once every 2.5 minutes: it removes the spells of Prodigal "
             "rare gems; a Spectral crystal's spell is not removed, nor are the spells of what he wears. He reads "
             "one line in chat (\"<its name> casts Nullify All Rares on you…\") and is covered in a large white "
             "effect. It stands on its own: place as many as the room needs in the Landblock editor.")


def rare_clearer(d, at, name="Rare Spell Clearer"):
    """The hot spot that casts Nullify All Rares on a player touching it, at most once in
    RARE_WAIT seconds, and the quest row that times it (section comment)."""
    from . import patterns as PT
    if at is not None:
        raise ValueError("A rare spell clearer stands on its own: start a new tree with it, then place it with "
                         "\"Place in the Landblock editor…\".")
    hot = PT.NewHotSpot(damage_type="Mana", damage=0, variance=0.0, seconds=1.0, message="", unseen=True,
                        monsters=False, setup=RARE_SETUP)
    w = PT.new_hot_spot(d, _stem(name, "building block"), hot)
    D.set_prop(w, D.INT, _PI["ActivationResponse"], ENUMS["ActivationResponse"]["Emote"])
    D.set_prop(w, D.INT, _PI["ItemSpellcraft"], RARE_SPELLCRAFT)
    _set(w, ACTIVATION, None, [D.action(0, INQ_QUEST, message=RARE_STAMP)])
    _set(w, QUEST_FAILURE, RARE_STAMP, [D.action(0, CAST_NOW, spell_Id=NULLIFY_RARES),
                                        D.action(1, STAMP_QUEST, message=RARE_STAMP)])
    d.start = w.class_id
    row, mine = d.add_quest(RARE_STAMP, RARE_WAIT, -1)
    if mine:
        quest = (f"The quest {RARE_STAMP} (a new file, {os.path.basename(d.quests[RARE_STAMP.casefold()].path)}): "
                 f"solvable again {RARE_WAIT} seconds after each stamp, any number of times (min_Delta {RARE_WAIT}, "
                 f"max_Solves -1; the server's quest_mindelta_rate multiplies the {RARE_WAIT}).")
    elif row is not None:
        quest = (f"The quest {RARE_STAMP} is already in the project (min_Delta {row.min_delta}, max_Solves "
                 f"{row.max_solves}) and is used as it is" + ("." if (row.min_delta, row.max_solves) == (RARE_WAIT, -1)
                                                             else f": a clearer made here wants {RARE_WAIT} and -1."))
    else:
        quest = f"A file named {RARE_STAMP}.sql is already in the project but is not a quest row: it is left alone."
    said = [f"A new building block {d.label(w.class_id)}: a hot spot nobody sees (HotSpot, Setup "
            f"0x{RARE_SETUP:08X}), touching players within {RARE_REACH} of where it stands.",
            f"Every second, a player touching it who was not stamped {RARE_STAMP} in the last 2.5 minutes "
            f"(InqQuest) has Nullify All Rares ({NULLIFY_RARES}) cast on him (CastSpellInstant) and is stamped "
            f"(StampQuest). It removes the spells of Prodigal rare gems; a Spectral crystal's spell is not removed, "
            f"nor are the spells of what he wears or wields, or the gems in his pack.",
            f"He reads one line in chat for each cast (\"{w.name} casts Nullify All Rares on you…\") and is covered "
            f"in a large white effect. He may resist; a player in god mode or made immortal does. One who is "
            f"standing still where it appears is not touched until he moves.",
            quest,
            f"Nothing makes it: place it in the Landblock editor (\"Place in the Landblock editor…\"), as many as the "
            f"room needs."]
    return said


TEMPLATES += [
    Template("summon_remover", "Removes summons", SUMMON_HOW + " " + POLICE_WHEN, summon_remover,
             [Param("name", "Building block's name", "text", "Summon Remover"), _SIGHT_PARAM],
             needs_node=True, wants_host=True),
    Template("booter", "Sends away players without a stamp", BOOT_HOW + " " + POLICE_WHEN, booter,
             [Param("name", "Building block's name", "text", "Booter"),
              Param("stamp", "The stamp that lets a player stay", "text", "",
                    "A quest name given to players by something else of yours (a quest, an NPC, a pick-up): "
                    "CamelCase, no spaces. Given once is enough"), _SIGHT_PARAM],
             needs_node=True, wants_host=True),
    Template("rare_clearer", "Clears players' own rare spells", CLEAR_HOW, rare_clearer,
             [Param("name", "Building block's name", "text", "Rare Spell Clearer",
                    "The name players read in chat: \"<name> casts Nullify All Rares on you…\"")]),
]
BY_KEY = {t.key: t for t in TEMPLATES}


def plain_values(values):
    """A template's answers as JSON keeps them: tuples as lists, the panel's own keys left out."""
    def plain(v):
        if isinstance(v, (list, tuple)):
            return [plain(x) for x in v]
        if isinstance(v, dict):
            return {str(k): plain(x) for k, x in v.items()}
        return v if v is None or isinstance(v, (str, int, float, bool)) else str(v)
    return {k: plain(v) for k, v in (values or {}).items() if k not in ("host", "stock_pick")}


def call(d, key, at, values, alone=False, lenient=False):
    """Run a template on the draft as it stands (inside `Draft.apply`). The
    weenies it makes are remembered as made by it, with its answers
    (`Draft.made_by`): a placeholder or a copy is not, and a template that
    names its own (waves) keeps what it named. `alone`: made with nothing
    above it even where the Build page wants a box picked first - a node of a
    saved encounter given a template (`saved.insert`), whose place in the tree
    the saved rows already hold. `lenient`: what the template cannot work
    without, left empty, is given a stand-in and the block is made and flagged
    rather than refused (`needs.py`: the page's "+ Add" and saved encounters)."""
    from . import needs as NE
    t = BY_KEY[key]
    if t.needs_node and at is None and not alone:
        raise ValueError(f"{t.title}: pick a node in the tree first.")
    need = {}
    if lenient:
        values, need = NE.stand_ins(d, key, values)
    before = set(d.new)
    out = t.fn(d, at, **values)
    made = sorted(w for w in set(d.new) - before if w not in d.stubs and w not in d.copies)
    for w in made:
        d.made_by.setdefault(w, {"template": key, "values": plain_values(values), "role": key,
                                 "group": made[0]})
    if need and made:
        NE.record(d, made, at, need)
        out = list(out) + [f"Still to fill in: {', '.join(dict(NE.NEEDS[key])[f] for f in need)}. Click the flag "
                           f"beside its box; nothing is written until then."]
    return out


def run(d, key, at, values):
    """Run a template on the draft as one undo step; returns its sentences."""
    return d.apply(call, key, at, values)
