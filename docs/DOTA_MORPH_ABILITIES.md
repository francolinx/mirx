# DOTA_MORPH_ABILITIES (S-36 item 2) — from OpenDota constants (current patch)

Fetched 2026-12-20 03:47 from api.opendota.com/api/constants/hero_abilities[npc_dota_hero_morphling] and /api/constants/abilities (patch number not recorded; refetch those two URLs to update).

## Waveform (`morphling_waveform`)
- desc: Morphling dissolves into liquid and surges forward, damaging enemy units in his path. Morphling is invulnerable during Waveform.
- behavior: Point Target
- dmg_type: Magical
- bkbpierce: No
- mc: 115
- cd: ['21', '18', '15', '12']
- attrib: [{'key': 'speed', 'header': 'SPEED:', 'value': '1250', 'generated': True}, {'key': 'width', 'header': 'WIDTH:', 'value': '200', 'generated': True}, {'key': 'abilitycharges', 'header': 'MAX CHARGES:', 'value': '0', 'generated': True}, {'key': 'abilitycastrange', 'header': 'CAST RANGE:', 'value': ['700', '775', '850', '925'], 'generated': True}, {'key': 'process_procs', 'header': 'PROCESS PROCS:', 'value': '0', 'generated': True}, {'key': 'abilitycastpoint', 'header': 'CAST TIME:', 'value': '0.25', 'generated': True}]

## Adaptive Strike (`morphling_adaptive_strike_agi`)
- desc: Launches a surge of water toward an enemy unit, stunning them, knocking them back, and dealing base damage plus additional damage based on Morphling's agility times a multiplier. If Morphling's agility is 50% higher than strength, the maximum agility multiplier is used.

Knockback distance and stun duration are based on Morphling's strength. If his strength is 50% higher than his agility, the maximum knockback distance and stun duration is used.
- behavior: Unit Target
- dmg_type: Magical
- bkbpierce: No
- target_type: ['Hero', 'Basic']
- target_team: Enemy
- mc: ['40', '50', '60', '70']
- cd: ['17', '14', '11', '8']
- attrib: [{'key': 'damage_base', 'header': 'BASE DAMAGE:', 'value': ['50', '70', '90', '110']}, {'key': 'damage_min', 'header': 'DAMAGE MIN AGI MULTIPLIER:', 'value': '0.5'}, {'key': 'damage_max', 'header': 'DAMAGE MAX AGI MULTIPLIER:', 'value': ['1', '1.5', '2', '2.5']}, {'key': 'stun_min', 'header': 'STUN MIN:', 'value': '0.5'}, {'key': 'stun_max', 'header': 'STUN MAX:', 'value': ['1.4', '1.8', '2.2', '2.6']}, {'key': 'knockback_min', 'header': 'KNOCKBACK MIN:', 'value': '50'}, {'key': 'knockback_max', 'header': 'KNOCKBACK MAX:', 'value': '350'}, {'key': 'knockback_duration', 'header': 'KNOCKBACK DUR … (truncated: see the OpenDota constants API for the rest)

## generic_hidden (`generic_hidden`)
- behavior: Hidden

## Attribute Shift (Agility Gain) (`morphling_morph_agi`)
- desc: Morphling shifts its form, pulling points from Strength and pouring them into Agility at a rate of 4. The process is reversible.
- behavior: No Target
- cd: 0
- attrib: [{'key': 'points_per_tick', 'header': 'POINTS PER TICK:', 'value': '1', 'generated': True}, {'key': 'morph_rate', 'header': 'MORPH RATE:', 'value': ['4', '8', '12', '16'], 'generated': True}, {'key': 'mana_cost', 'header': 'MANA COST PER SECOND:', 'value': '10'}, {'key': 'castable_while_stunned', 'header': 'CASTABLE WHILE STUNNED:', 'value': '0', 'generated': True}]

## Attribute Shift (Strength Gain) (`morphling_morph_str`)
- desc: Morphling shifts its form, pulling points from Agility and pouring them into Strength at a rate of 4. The process is reversible.
- behavior: No Target
- cd: 0
- attrib: [{'key': 'points_per_tick', 'header': 'POINTS PER TICK:', 'value': '1', 'generated': True}, {'key': 'morph_rate', 'header': 'MORPH RATE:', 'value': ['4', '8', '12', '16'], 'generated': True}, {'key': 'mana_cost', 'header': 'MANA COST PER SECOND:', 'value': '10'}, {'key': 'castable_while_stunned', 'header': 'CASTABLE WHILE STUNNED:', 'value': '0', 'generated': True}]

## Morph (`morphling_replicate`)
- desc: Morphling changes his form to match the targeted enemy, gaining their basic abilities and changing his primary attribute based on his target. Can be toggled for the duration of the ability.
- behavior: Unit Target
- bkbpierce: Yes
- mc: 50
- cd: ['125', '90', '55']
- attrib: [{'key': 'duration', 'header': 'DURATION:', 'value': '24'}, {'key': 'scepter_echo_count', 'header': 'ECHOES:', 'value': '0'}, {'key': 'scepter_echo_cast_delay', 'header': 'DELAY BETWEEN ECHOES:', 'value': '0'}, {'key': 'scepter_echo_damage_outgoing_pct', 'header': 'FIRST ECHO EFFECT:', 'value': '0%'}, {'key': 'abilitycastrange', 'header': 'CAST RANGE:', 'value': ['700', '850', '1000'], 'generated': True}, {'key': 'abilitycastpoint', 'header': 'CAST TIME:', 'value': '0.25', 'generated': True}]

## Morph Replicate (`morphling_morph_replicate`)
- desc: Toggles Morphling's form between his own and the replicated enemy.
- behavior: ['No Target', 'Hidden', 'Instant Cast']
- mc: 0
- cd: 2

## generic_hidden (`generic_hidden`)
- behavior: Hidden

## Ebb and Flow (`morphling_ebb_and_flow`)
- desc: Morphling receives bonus cast range and slow resistance based on his current Strength, and attack range and movement speed based on his current Agility. These bonuses persist if he is morphed into another hero.
- behavior: ['Passive', 'Hidden']
- attrib: [{'key': 'swell_up_duration', 'header': 'SWELL UP DURATION:', 'value': '1.5', 'generated': True}, {'key': 'swell_down_duration', 'header': 'SWELL DOWN DURATION:', 'value': '1', 'generated': True}, {'key': 'swell_duration', 'header': 'SWELL DURATION:', 'value': '5.2', 'generated': True}, {'key': 'max_swell_duration', 'header': 'MAX SWELL DURATION:', 'value': '2.7', 'generated': True}, {'key': 'model_scale', 'header': 'MODEL SCALE:', 'value': '40', 'generated': True}, {'key': 'stats_pct', 'header': 'STATS PCT:', 'value': '25', 'generated': True}, {'key': 'attack_range_per_agi', 'header': 'AGILIT … (truncated: see the OpenDota constants API for the rest)

