"""The mystery signals: what you find, what you can do about it and what comes of it. mystery_signals.py runs them.

Every event happens at most once in a campaign. ``honest`` is the chance that it is what it seems. A choice leads to
its ``good`` outcome when it is, and to ``bad`` when it is not (or to ``good`` when there is no ``bad``).
The last choice of an event also counts when you jump away without an answer. ``scan`` is what a close scan shows: a clue, not a verdict.

An outcome is (text, effects). Effects:
    ('credits', n)             ('item', key, n)  adrift beside you         ('stand', faction, n)
    ('hurt', share of hull)    ('ambush', kinds) attackers, now            ('echo', jumps, key)  an outcome from ECHOES, later
    ('mark', name, n)          a lasting consequence from MARKS            ('unmark', name)
"""

MARKS = {
    'engineer': ('The rescued engineer', 'Out of fights, your hull repairs itself up to 60%.'),
    'navigator': ('The ship\'s mind', 'Marks a hidden site for you each time you arrive in a system.'),
    'relic': ('The singing relic', 'Brings you 3 research data with every jump, and cultists every few jumps.'),
    'grudge': ('A raider grudge', 'Raiders hunt you every few jumps until you have beaten them off.'),
    'healer': ('Known as a healer', 'Passengers pay 15% more.'),
    'foresight': ('The recording', 'Once, when your ship would be destroyed, it survives.'),
}
RAIDERS = ('raider_scout', 'raider_gunship', 'raider_gunship')
CULTISTS = ('cult_beamship', 'cult_beamship')

EVENTS = {
    'stranded': dict(
        title='A stranded crew', honest=.55,
        text='A freighter drifts without engines. "Please, our air is running out. Come alongside and take us off."',
        scan=('Six life signs, weak and close together. The hull is cold.', 'Six life signs, strong and spread out. One of them sits by a warm reactor.'),
        choices=(
            dict(label='Come alongside', good=('Six exhausted people climb aboard. "We will not forget this."', (('stand', 'union', 4), ('echo', 4, 'crew_thanks'))),
                 bad=('The airlock is empty. Engines light up around you: it was bait!', (('ambush', RAIDERS),))),
            dict(label='Fire a warning shot', good=('"Are you mad? We are dying here!" Somebody records your name.', (('stand', 'union', -6), ('echo', 3, 'crew_lost'))),
                 bad=('The "wreck" starts its engines and runs. It drops the cargo it had taken from others.', (('item', 'weapon_parts', 8), ('item', 'scrap', 15)))),
            dict(label='Move on', good=('You leave them behind.', (('echo', 3, 'crew_lost'),)), bad=('You leave. Behind you, the "stranded" ship starts its engines.', ())))),
    'relic': dict(
        title='A singing relic', honest=1.0,
        text='An alien object turns slowly in the dark. You hear it through the hull, although there is no air to carry the sound.',
        scan=('It sends out a steady call. Somebody will be listening.', ''),
        choices=(
            dict(label='Take it aboard', good=('The song fills your ship. Your instruments record more than they ever have.', (('mark', 'relic', 1), ('echo', 7, 'relic_buyer')))),
            dict(label='Break it up', good=('It goes quiet with something like a sigh. The pieces are worth keeping.', (('item', 'alien_fragments', 3), ('stand', 'helix', -4)))),
            dict(label='Move on', good=('You leave it to its song.', ())))),
    'mind': dict(
        title='The mind in the wreck', honest=.6,
        text='The crew of this survey ship died long ago. Its computer did not. "Take me with you. I know where everything is."',
        scan=('Its logs are complete, down to the last day.', 'Its logs have gaps, always just before a ship was lost.'),
        choices=(
            dict(label='Take it aboard', good=('"Thank you. I will be useful." A new voice joins your bridge.', (('mark', 'navigator', 1),)),
                 bad=('"Thank you. I will be useful." A new voice joins your bridge.', (('mark', 'navigator', 1), ('echo', 5, 'mind_theft')))),
            dict(label='Wipe it and take the core', good=('"Please do not." Then it is silent.', (('item', 'research_data', 14), ('item', 'engine_parts', 5)))),
            dict(label='Move on', good=('"I will wait," it says. "I am good at waiting."', ())))),
    'defector': dict(
        title='A pilot on the run', honest=.6,
        text='A small Helix ship hides behind a rock. "I have proof of what they do to their test pilots. Hide me until they have passed."',
        scan=('The hull carries real Helix scars: their own cannons did this.', 'The scars on the hull are painted on.'),
        choices=(
            dict(label='Hide the pilot', good=('Helix ships pass by and ask questions. You have seen nothing.', (('stand', 'helix', -6), ('echo', 4, 'proof'))),
                 bad=('A flash, and half your screens go dark. The "pilot" leaves with your cash box.', (('credits', -400), ('hurt', .1)))),
            dict(label='Call Helix', good=('They take the pilot away without a word, and pay you well.', (('credits', 700), ('stand', 'helix', 6), ('stand', 'union', -5))),
                 bad=('"That thief again! Thank you." Helix pays the reward.', (('credits', 700), ('stand', 'helix', 6)))),
            dict(label='Move on', good=('You were never here.', ())))),
    'cache': dict(
        title='A box with a warning', honest=.5,
        text='A sealed container, and a voice on repeat: "Property of the Belt Cooperative. Do not open. This is not a joke."',
        scan=('Metal, tightly packed. The seal is old and unbroken.', 'Something inside is ticking. The seal is new.'),
        choices=(
            dict(label='Open it', good=('Wages for a mine that closed years ago. Nobody is left to claim them.', (('credits', 900), ('item', 'shield_parts', 6))),
                 bad=('It was not a joke.', (('hurt', .35), ('item', 'scrap', 12)))),
            dict(label='Tell the Belt Cooperative', good=('"We have looked for that for years." They sound impressed.', (('stand', 'belt', 8), ('echo', 3, 'belt_thanks'))),
                 bad=('"Thank you for not touching it." You hear shouting in the background.', (('stand', 'belt', 8),))),
            dict(label='Move on', good=('The voice fades behind you.', ())))),
    'raider': dict(
        title='An enemy in need', honest=.65,
        text='A raider captain, alone in a shot-up ship. "My own crew did this. Patch me up and I owe you. Or take your shot."',
        scan=('Raider weapons made these holes, from close behind.', 'The holes are real. So is the raider tracker that has just come on.'),
        choices=(
            dict(label='Patch the ship up (300 credits)', cost=300, good=('"Never thought I would thank one of you."', (('unmark', 'grudge'), ('echo', 4, 'raider_tip'))),
                 bad=('"Never thought you would fall for it." The rest of the crew was not far away.', (('ambush', RAIDERS),))),
            dict(label='Take the shot', good=('It is over quickly. The Union pays, and the captain\'s friends take note.', (('credits', 500), ('stand', 'union', 4), ('mark', 'grudge', 2)))),
            dict(label='Move on', good=('"That is fair," says the captain.', ())))),
    'liner': dict(
        title='The quarantined liner', honest=.75,
        text='A passenger liner with a yellow light. "We have a fever aboard and no medicine. Every station has turned us away."',
        scan=('Two hundred life signs. Many of them hardly move.', 'Twelve life signs, all of them on the bridge.'),
        choices=(
            dict(label='Pay for medicine (400 credits)', cost=400, good=('Your drones carry the crates over. Children wave from the windows.', (('mark', 'healer', 1), ('echo', 4, 'liner_thanks'))),
                 bad=('The yellow light goes out, and the "liner" leaves with your money. You hear laughter.', ())),
            dict(label='Report them', good=('Patrols lead the liner away. You never learn where to.', (('credits', 250), ('stand', 'belt', -5))),
                 bad=('The patrols know this ship: swindlers. You get the reward.', (('credits', 600), ('stand', 'belt', 3)))),
            dict(label='Move on', good=('The yellow light blinks behind you for a long time.', ())))),
    'recording': dict(
        title='Your own voice', honest=1.0,
        text='The signal is a recording. It is you, out of breath, calling for help. It is dated next year.',
        scan=('The voice is yours. So is the engine noise behind it.', ''),
        choices=(
            dict(label='Listen to the end', good=('Now you know which way to turn when it happens.', (('mark', 'foresight', 1),))),
            dict(label='Sell it to Helix', good=('They ask no questions. That worries you more than anything.', (('credits', 1200), ('stand', 'helix', 5)))),
            dict(label='Delete it', good=('Some things are better left unheard.', ())))),
}

# What comes of it later.
ECHOES = {
    'crew_thanks': ('The crew you rescued has found work. Their engineer would rather stay with you, and they send their savings.',
                    (('credits', 500), ('mark', 'engineer', 1))),
    'crew_lost': ('News of a freighter found with its crew dead. A ship like yours was seen there.', (('stand', 'union', -4),)),
    'relic_buyer': ('A collector heard the relic. They take it off your hands before the cultists do, for a good price.', (('credits', 1500), ('unmark', 'relic'))),
    'mind_theft': ('The ship\'s mind is gone. So is a part of your money. "I did say I knew where everything is."', (('credits', -900), ('unmark', 'navigator'))),
    'proof': ('The pilot\'s proof is all over the news. The Union thanks the friend who made it possible.', (('credits', 800), ('stand', 'union', 8))),
    'belt_thanks': ('The Belt Cooperative found the owners of the box. They share.', (('credits', 600),)),
    'raider_tip': ('A message without a sender: "We are even." It holds the key to a raider account.', (('credits', 1300),)),
    'liner_thanks': ('The liner is healthy again, and its passengers talk about you at every station.', (('stand', 'union', 4), ('stand', 'helix', 4), ('stand', 'belt', 4))),
}
