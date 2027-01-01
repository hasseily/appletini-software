# Iron Wire

An original industrial rock single for the Apple II. Two singers catch the
last train home. Halfway through the song they take over the rhythm section.

**2:09 · 78 bars · D minor · 145 BPM** at the NTSC clock. Use headphones to
hear the two SSI-263s trade lines, split into harmony and change sides in the
percussion break.

## Play both mixes on one disk

Boot [Iron-Wire.hdv](Iron-Wire.hdv) on SmartPort. Press **1** for Classic or
**2** for Live DSP. **Esc** takes you back to the selector. Press **Esc** there
to quit to ProDOS. The selector leaves your acceleration settings alone.
At 33 MHz or TURBO you can audition both mixes at their original tempo.

| Choice | Standalone disk with automatic playback | What plays |
|---|---|---|
| 1 · Classic | [Iron-Wire-1MHz.hdv](Iron-Wire-1MHz.hdv) | Runs on a stock enhanced Apple IIe. Twelve hardware channels play the band. |
| 2 · Live DSP | [Iron-Wire-33MHz.hdv](Iron-Wire-33MHz.hdv) | Set 33 MHz or TURBO before playback. Eight AY outputs carry a stereo software mix. Four play hardware parts. |

All three images are 800 KiB. Use a **65C02**,
a **native Phasor in slot 4**, and **two SSI-263s**. Turn off Mockingboard-only
mode. On Appletini use the native SSI model introduced in F1.2.5. Start with
the default stereo pan and AY-8913 levels. Both editions use the same tuning
and clock subdivision. On PAL they play together about 0.48% lower and slower.

During playback **M** cycles through the full mix, isolated
speech (VOX) and instruments (BAND). **R** restarts. **Esc** silences the card
and returns to the selector, or quits to ProDOS on a standalone disk.
At the end the player waits for R or Esc.

## Listening guide

| Time | Listen for |
|---|---|
| 0:00 | Eight instrumental bars open with a kick, clipped power chords and a bent guitar note. The bass enters on the second bar. |
| 0:07 | The 3+3+2 riff kicks in. In Live DSP, listen for a different guitar in each ear and the double pedal underneath. The bent lead comes back from the other side three sixteenths later. |
| 0:13 | The singers trade two short lines at a time. The lead guitar answers each pair. |
| 0:26 | A rising guitar figure leads into the chorus. |
| 0:33 | The singers harmonize briefly on “Iron wire.” The right voice sings “Sing it high” and the left answers “Light the sky.” |
| 0:40 | The lead guitar takes over for four bars. |
| 1:26 | The band drops out. One mouth becomes the bass drum while the other plays the hats and snare. They swap jobs a bar later. |
| 1:29 | The mouths cross in pitch as their filter clocks sweep the other way. In the accelerated mix the two pitch curves also drive a ring modulator. Press M twice to hear that layer without the voices. |
| 1:33 | Listen for the pinched harmonics in Live DSP. The singers trade wah phrases over the tapped run. |
| 1:39 | Live DSP locks a double kick to the sixteenths, then dives two octaves and cuts the guitars before the last chorus. |
| 1:46 | The last chorus adds a high guitar part, followed by the returning riff and three final hits. |

## Lyrics

| Verse 1 | Verse 2 | Chorus |
|---|---|---|
| Shift bell | Cold rail | Iron wire! |
| Half past three | Bare feet | Sing it high |
| One last train | Steel drum | Iron wire! |
| And you and me | Under the street | Light the sky |

The chorus follows each verse and returns after the solo. The two voices
sing “Iron wire!” together once more on the final hits.

## Playing on a development machine

From the root of this checkout, run one command and enable sound in the
browser. The [Appletini runner](../../tools/appletini/README.md) builds locally.

```sh
./emulator/appletini play --profile vtw33 --disk music/iron_wire/Iron-Wire.hdv --system WIRE.SYSTEM
./emulator/appletini play --profile mhz1 --disk music/iron_wire/Iron-Wire-1MHz.hdv --system WIRE.SYSTEM
./emulator/appletini play --profile vtw33 --disk music/iron_wire/Iron-Wire-33MHz.hdv --system WIRE.SYSTEM
```

Run `./emulator/appletini profiles` to see which timing models are installed.
Use `vtw33` to play either mix. If the runner lists `turbo`, you can also
use that profile for the revised TURBO model. The historical `turbo-f122`
profile applies a 512-cycle write slowdown by default and triggers the
Live DSP guard. Browser playback depends on host throughput. The offline
WAV captures use guest timing.

## Slot slowdown and firmware

For Live DSP, use **zero write slowdown** where available. If
your firmware exempts virtual sound writes, leave the detection window alone.
The player measures a burst of slot writes at startup. If it displays
**SLOW SLOT 4**, check acceleration and reduce write slowdown, then press R.
Classic works with ordinary slow slot access. Keep the selected speed
and slot settings steady during playback. The sample interrupt assumes the
Phasor timer is the only active IRQ source.

Two versions of the sibling checkout identify themselves as F1.2.5. Release
`886ea50` applies the slot window to both reads and writes. The local revision
`620cc36` exempts virtual Phasor writes. Both versions force a default window
if the virtual card is enabled and the stored duration is zero. Their local
menu differs from configurations offering 0, 16, 32 and 64 cycles. The player
doesn't change firmware settings or branch on a version number.

## Under the hood

[score.py](score.py) holds the complete original riffs, lyrics, hand-timed
phonemes and arrangement. Its `live_take` function adds guitar pickups,
fills and pedal patterns while leaving both vocal tracks intact.
[compile.py](compile.py) pools identical
bars and builds envelopes and pitch tables.

Each player loads at $2000 and holds the whole performance. On the combined
disk [menu.s](menu.s) stays at $0800. It loads WIRE1.SYSTEM or WIRE33.SYSTEM
and redirects the in-memory QUIT and its key caption back to the selector.
Both files are identical to the players on the standalone disks. There are
no disk reads during playback, external samples or recorded vocals.

### Classic

| PSG | A | B | C |
|---|---|---|---|
| VIA 0 primary | Guitar root | Fifth | Snare noise |
| VIA 1 primary | Detuned octave | Lead | Closed and open hats |
| VIA 0 secondary | Bass | Lead echo | Kick |
| VIA 1 secondary | Countermelody | Crash and toms | Snare body |

[band.inc](band.inc) uses all four noise sources and all four envelope
generators. The first two envelopes strike the snare and hats. The third
creates a tuned sawtooth with both mixer gates high. The fourth multiplies
a square wave by a repeating triangle at half its frequency. The player
suppresses redundant writes except for envelope restarts.

### Vocals and timing

[voices.inc](voices.inc) programs both SSI sockets independently in mode 2.
All five registers are used. The note period P also gives SSI inflection
4096 − P because the native PSG clock is twice effective XCK. Individual
scoops, delayed vibrato, filter changes and gain adjustments can therefore
move while a phoneme sustains. Synthetic consonants can sound indistinct.
The screen shows the words for each socket separately.

[player.s](player.s) divides VIA 1 timer 1 by 10,560 bus clocks per score
tick, ten ticks per sixteenth. The slow build polls IFR with IRQs masked.

### Live DSP

[amp.py](amp.py) builds two different overdriven guitar sounds from the
individual harmonics of a root, fifth and octave. Each has its own pick
position, string phases and speaker response. [electric.inc](electric.inc)
staggers the attacks by one score tick. Open chords ring out, while a
palm mute dies before the next sixteenth. The lead switches to harmonics
on held notes and bends into a dive before the final chorus.

[kit.py](kit.py) synthesizes five short PCM hits from drumhead modes,
stick noise, wire rattle, metal resonances and room reflections. The player
can overlap them, pitch the tom three ways and play a quieter snare grace
note. A separate pick scrape fires on guitar strokes.

[dsp.inc](dsp.inc) advances four phase accumulators for two rhythm guitars,
bass and lead at 10.63 kHz. It mixes the percussion and adds a 3,300-sample
feedback delay on the opposite side from the lead. During the SSI slides
it multiplies two sine carriers tuned to the actual inflection controls.
Each VIA drives two AYs together. Channels A and C carry complementary
nonlinear volume codes for that side of the mix. Channel B remains
independent on each chip for snare noise, hats, bass and organ or cymbals.
The mixer issues 15 slot stores per stereo pair including the timer
acknowledgment. No slot reads occur in the audio loop.

The player saves and restores the language-card IRQ vector. It normally
takes an interrupt every 96 bus clocks and advances the score every 110
samples. If the startup probe detects short write slowdowns, each IRQ
runs the mixer twice, averages adjacent samples and sends one stereo pair
every 192 clocks (5.31 kHz). This costs treble but preserves tempo and
tuning. The revised TURBO model and zero write slowdown use full rate.

## Build and verify

From this directory, use Python 3.10+, make, ca65 and ld65. The packer uses
the existing ProDOS 2.4.3 master in the repository. Execution checks require
the runner's C compiler and speech capture adds a C++17 compiler.

```sh
make
make check
make audio
python3 check.py --rom ../../../appletini-one/Assets/ROMs/Apple2e_Enhanced.rom
python3 check_menu.py --rom ../../../appletini-one/Assets/ROMs/Apple2e_Enhanced.rom
```

With a runner that provides the revised `turbo` profile and
`--phasor-slowdown`, you can also run these full playback checks.

```sh
python3 check.py --full turbo
python3 check.py --full turbo-f122 --window 16
python3 check.py --full turbo-f122 --window 32
```

`make check` exercises the instrumental opening, controls, slow-slot warning, silence and
vector restoration. [check_menu.py](check_menu.py) checks both menu selections,
returning to the chooser and the standalone player bytes.
[sweep.py](sweep.py) tests startup and ten frames of playback at zero, powers of two from 16 to 65,536 and 65,535 cycles. The
native cost input allows both endpoints for simulation. The sweep always
tests the historical F1.2.2 model and also tests the revised virtual card
when the `appletini-native` variant is available. The revised model passes
the sweep. In the older read/write slowdown model the player starts
at full rate at 0, at half output rate at 16 and 32, and stops before enabling
interrupts at 64 and above.

`make audio` runs both standalone disks to completion and saves stereo 48 kHz WAVs under
`build/`. `make mp3` also encodes 256 kbps listening copies with FFmpeg. The
full test checks the voice-free intro, title harmony and accelerated pitch
crossing. It samples the emulated card registers, checks all twelve outputs,
four noise sources and four envelopes, and verifies 12,480 score ticks.
Live DSP takes 1,372,800 sample interrupts at full rate or 686,400 with
paired samples.

These are emulator checks. Fixed speeds omit some hardware waits.
TURBO models batched screen
writes, synchronization and slot access, with uncalibrated bus costs.
The disks and mix still need an audition on physical hardware.
