"""Registry of RP6502-SheepDog's OPL2 music tracks.

All 4 tracks use warm acoustic/orchestral/folk OPL2 patches from RPTracker's
256-patch `gm_bank` across channels 0..6, leaving SFX completely separate on
RP6502's 8-channel Stereo PSG and 11 kHz PCM!
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class MoodPreset:
    key_root: int
    scale: str
    bpm: float
    intensity: float
    target_seconds: float = 95.0
    lead_octave: int = 5
    arp_octave: int = 4
    bass_octave: int = 2
    use_drums: bool = True
    meter: str = "4/4"
    form: str = "song"


@dataclass
class TrackSpec:
    resource: str
    description: str
    aliases: list
    mood: MoodPreset
    default_style: int
    default_seed: int
    skip_intro: bool = False
    default_prog: tuple | None = None
    default_patch: dict | None = None
    default_vol: dict | None = None


TRACKS: list[TrackSpec] = [
    TrackSpec(
        resource="Title",
        description="Morning on the Hill — lilting 6/8 G-major highland pastoral theme",
        aliases=["title"],
        # Style 9 (silvergun) in 6/8 G major: warm Flute lead, Orchestral Harp
        # ostinato, Acoustic Bass, String Ensemble pad, soft light kit!
        mood=MoodPreset(
            key_root=7, scale="major", bpm=104, intensity=0.38,
            target_seconds=145.0, lead_octave=5, arp_octave=4, bass_octave=2,
            use_drums=True, meter="6/8", form="song",
        ),
        default_style=9,   # silvergun 6/8 orchestral/folk jig
        default_seed=1707,
        skip_intro=True,
        default_prog=(1, 7),  # I IV V I & vi IV I V (warm sunny folk progressions)
        # Flute (49), Orchestral Harp (2E), Acoustic Bass (20), String Ensemble (30)
        default_patch={"lead": 0x49, "arp": 0x2E, "bass": 0x20, "pad": 0x30},
        default_vol={"pad": -3, "kick": -2, "snare": -3, "hat": -5},
    ),
    TrackSpec(
        resource="Field",
        description="Stage 1: Meadow — lively D-major acoustic folk/fusion herding groove (layers open as pen fills)",
        aliases=["field", "meadow"],
        # Style 13 (fusion) in D major: joyful Violin/Fiddle lead, Acoustic Guitar
        # comping, Picked Acoustic Bass, Warm Strings pad, bouncy groove!
        # skip_intro=True so all 7 voices are active from bar 0 and dynamic voice
        # masking opens layers every 5 sheep penned!
        mood=MoodPreset(
            key_root=2, scale="major", bpm=124, intensity=0.50,
            target_seconds=150.0, lead_octave=5, arp_octave=4, bass_octave=2,
            use_drums=True, meter="4/4", form="song",
        ),
        default_style=13,  # fusion
        default_seed=2412,
        skip_intro=True,
        default_prog=(1, 3),
        # Violin (28), Acoustic Guitar steel (19), Acoustic Bass (20), String Ensemble 2 (31)
        default_patch={"lead": 0x28, "arp": 0x19, "bass": 0x20, "pad": 0x31},
        default_vol={"pad": -3, "hat": -4},
    ),
    TrackSpec(
        resource="Hills",
        description="Stage 2: Hills — breezy A-major accordion & banjo hill-country romp",
        aliases=["hills"],
        # Style 12 (chiparcade) in A major: cheerful Accordion lead, sparkling
        # Banjo arpeggios, Fingered Bass, Warm Strings pad!
        mood=MoodPreset(
            key_root=9, scale="major", bpm=134, intensity=0.58,
            target_seconds=140.0, lead_octave=5, arp_octave=4, bass_octave=2,
            use_drums=True, meter="4/4", form="song",
        ),
        default_style=12,  # chiparcade
        default_seed=3108,
        skip_intro=True,
        default_prog=(1, 4),
        # Accordion (15), Banjo (69), Electric Bass Finger (21), String Ensemble 1 (30)
        default_patch={"lead": 0x15, "arp": 0x69, "bass": 0x21, "pad": 0x30},
        default_vol={"pad": -3, "hat": -4},
    ),
    TrackSpec(
        resource="Highlands",
        description="Stage 3: Highlands — dramatic E-minor mist-shrouded highland pursuit",
        aliases=["highlands"],
        # Style 14 (airwolf) in E minor: heroic French Horn lead, driving
        # Orchestral Harp ostinato, Contrabass, Slow Strings pad!
        mood=MoodPreset(
            key_root=4, scale="minor", bpm=140, intensity=0.72,
            target_seconds=140.0, lead_octave=5, arp_octave=4, bass_octave=2,
            use_drums=True, meter="4/4", form="song",
        ),
        default_style=14,  # airwolf
        default_seed=4409,
        skip_intro=True,
        default_prog=(0, 2),
        # French Horn (3C), Orchestral Harp (2E), Contrabass (2B), String Ensemble 2 (31)
        default_patch={"lead": 0x3C, "arp": 0x2E, "bass": 0x2B, "pad": 0x31},
        default_vol={"pad": -3, "hat": -4},
    ),
    TrackSpec(
        resource="Chaos",
        description="Stage 4: Chaos — frantic D-minor farmyard stampede chase",
        aliases=["chaos"],
        # Style 11 (eurobeat) in D minor: urgent Brass Section lead, razor-sharp
        # Harpsichord 16th-note scramble, Slap Bass, Synth Strings!
        mood=MoodPreset(
            key_root=2, scale="minor", bpm=154, intensity=0.88,
            target_seconds=135.0, lead_octave=5, arp_octave=4, bass_octave=2,
            use_drums=True, meter="4/4", form="song",
        ),
        default_style=11,  # eurobeat
        default_seed=6604,
        skip_intro=True,
        default_prog=(0, 3),
        # Brass Section (3D), Harpsichord (06), Slap Bass 1 (24), Synth Strings 1 (32)
        default_patch={"lead": 0x3D, "arp": 0x06, "bass": 0x24, "pad": 0x32},
        default_vol={"pad": -3, "hat": -3},
    ),
    TrackSpec(
        resource="Won",
        description="All Penned! — triumphant D-major celebratory highland fanfare",
        aliases=["won"],
        # Style 9 (silvergun) major celebratory fanfare: Trumpet + Harp + Strings!
        mood=MoodPreset(
            key_root=2, scale="major", bpm=144, intensity=0.68,
            target_seconds=90.0, lead_octave=5, arp_octave=4, bass_octave=2,
            use_drums=True, meter="4/4", form="song",
        ),
        default_style=9,   # silvergun
        default_seed=2424,
        skip_intro=True,
        default_prog=(0, 1),  # I bVI bVII I heroic & I IV V I celebratory!
        # Trumpet (38), Orchestral Harp (2E), Contrabass (2B), String Ensemble (30)
        default_patch={"lead": 0x38, "arp": 0x2E, "bass": 0x2B, "pad": 0x30},
        default_vol={"pad": -2, "hat": -3},
    ),
    TrackSpec(
        resource="Over",
        description="Time Up — gentle D-minor twilight acoustic reflection",
        aliases=["over"],
        # Style 9 (silvergun) slow minor: Oboe + Harp + Cello + Warm Strings!
        mood=MoodPreset(
            key_root=2, scale="minor", bpm=84, intensity=0.25,
            target_seconds=80.0, lead_octave=5, arp_octave=4, bass_octave=2,
            use_drums=True, meter="4/4", form="song",
        ),
        default_style=9,   # silvergun
        default_seed=500,
        skip_intro=True,
        default_prog=(1, 5),  # i iv bVII bIII & i iv V i
        # Oboe (44), Orchestral Harp (2E), Cello (2A), Slow Strings (31)
        default_patch={"lead": 0x44, "arp": 0x2E, "bass": 0x2A, "pad": 0x31},
        default_vol={"pad": -3, "kick": -4, "snare": -4, "hat": -6},
    ),
]

_ALIAS_INDEX = {}
for _t in TRACKS:
    _ALIAS_INDEX[_t.resource] = _t
    for _a in _t.aliases:
        _ALIAS_INDEX[_a] = _t


def resolve(name: str) -> TrackSpec:
    key = name.strip().lower()
    for candidate_key, spec in _ALIAS_INDEX.items():
        if candidate_key.lower() == key:
            return spec
    raise KeyError(f"unknown track '{name}'. Known: {sorted(set(_ALIAS_INDEX.keys()))}")
