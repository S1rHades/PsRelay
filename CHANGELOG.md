# Changelog

## v2.55

**A graphics chip that slows down delays the picture less** (Windows)

- **PSRelay now reacts when drawing gets much slower than it was,** not only when it no longer fits in a frame. On 26 December drawing went from 8 to 20 ms in the middle of a stream at 30 fps, and nothing was done about it.
- **Only the colour gets lighter,** after about 2 seconds: its enlarging from half size, part of the costliest step, is done a simpler way. Very fine colour detail is a little softer meanwhile. FSR stays on.
- **The full picture returns** once the chip has been fast again for a minute.
- **When the chip really can't keep up, the colour goes first,** before frame generation and FSR, which then may not have to go at all.
- **A reconnect remembers how fast the chip normally is.**

At normal speed the picture is the same as before. A stream that starts on an already slow chip isn't helped until it can't keep up, because PSRelay hasn't seen that chip's normal speed yet. Checked in tests; how much time it saves isn't measured on a PC yet.

## v2.54

**Steadier streams, from what the logs of the last three days showed**

- **Quiet scenes stutter less on Wi-Fi** (Windows). A PC's Wi-Fi can doze off between packets when little arrives, and everything then waits about a tenth of a second. When PSRelay sees that happen three times in a minute, it sends the controller's state more often, which should keep the Wi-Fi awake. Nothing changes for streams without such pauses.
- **A connection through PSN that isn't going to work ends sooner:** 10 seconds instead of 30 to 45. The PS5's answer came within 2 seconds in almost every connection that worked, and never after 14.
- **FSR comes back** (Windows). When the graphics chip slowed down, PSRelay switched to a lighter picture for the rest of the stream. It now goes back once the chip has been fast again for a minute, twice at most.
- **After a stream, pauses in quiet scenes are put down to your Wi-Fi,** with advice that fits, instead of a lower bitrate.
- **The stream's log says when the PC is plugged in, on battery or saving power,** because that can slow both the graphics chip and the Wi-Fi.

Checked in tests; not tried on a PC or a PS5 yet.

## v2.53

**Another round of small things**

**While you play** (Windows)

- **PSRelay tells you when the controller drops out,** and when it's back. The PS5 can't tell, so the game keeps running.
- **The sound carries on when headphones you picked are unplugged:** it moves to Windows' own output. Your choice is kept for the next stream.
- **"Marked" leaves the picture after 5 seconds** instead of 12.

**Menus**

- **Look: the names beside Colour and App icon fit their rows** at the size of a laptop screen.
- **Custom says "Your own mix"** under Quality and Feel, instead of an empty tile.
- **L1 and R1 are shown together** wherever both work: other PS5s on the home screen, and What's new. The one you press lights up again, and so do L2 and R2.
- **Messages that were still in English** in the other languages: about 25, such as why a stream ended, a graphics chip that can't keep up, and a damaged settings file.

Checked in the built-in test pages; not tried on a PC or a PS5 yet.

## v2.52

**Swipes on the controller's touchpad** (Android TV)

- **Dragging a finger across the touchpad now goes to the PS5,** with one finger or two. Until now only pressing it did, so a game that asks for a swipe never got it.
- Pressing the touchpad works as before.
- **Opening the stream menu lets go of everything you hold.** A stick or button still held when the menu opened could stay held on the PS5 until you closed it.

Checked in unit tests; not tried on a TV yet. It needs Android 8 or newer, and a TV that lets apps see the controller's touchpad. The stream's log now says whether yours does.

## v2.51

**Fifteen small things, most of them found in stream logs**

**Connecting**

- **A PS5 that's slow to answer gets more time** (through PSN). While it still talks to PSRelay, PSRelay waits up to 45 seconds for the last details instead of hanging up at 30 and starting over.
- **The first connection isn't a "reconnect".** When a try fails before any picture came, the screen says "Trying again".
- **It says why in plain words,** instead of "stopped unexpectedly (code 2)" (Windows).
- **"Ready in about" is right for the way you connect.** Home and PSN each have their own time, and one slow connect no longer moves it much.
- **A PS5 with a login PIN works on Windows.** PSRelay asks for it and you type it with the controller. It's kept until the stream ends, for reconnects, and never saved.

**While you play** (Windows)

- **The Control Center opens without a stutter the first time.** It's made ready before the stream is shown.
- **Hold the menu button for a shorter time:** 0.45 seconds instead of 0.6.
- **The picture arrives clean.** PSRelay's own screen stays until the picture runs steadily, up to about a second longer.

**After a stream** (Windows)

- **Streams under 5 minutes get no grade** and no advice about your bitrate.
- **Only real drops count as reconnects:** not tries before the first picture, and a drop that took three tries is one drop. Your earlier streams are counted again the same way.
- **The graph fits what came** when the PS5 aimed far higher, and its key says how high.
- **Three tips after a stream** were still in English in the other languages.
- **"No drops"** instead of "0.0 drops an hour".

**Menus**

- **A list that's cut off always fades at its foot,** also when only half a row is hidden.
- **Enter on a keyboard presses the on-screen key again,** instead of closing the on-screen keyboard.
- **Your streams shows L1 and R1 together** for changing the page.

Checked in the built-in test pages and the engine's own tests; not tried on a PS5 or a TV yet.

## v2.50

**Your month as stacks of chips** (Windows)

- **"Your streams", Month, now shows how much you played each day.** Every day has a stack, one chip for every 15 minutes. The day you're on turns blue and its chips come apart so you can count them.
- **In a month with long days a chip stands for more**, 30 minutes up to 2 hours. The line under the picture says how much.

Checked in the built-in test pages; not tried on a PC yet.

## v2.49

**Every menu, tidied up** (from a design review; Windows and Android TV)

- **Only two things glow:** the ring you're on, and the lights of the PS5 and the controller. Windows, buttons, bars and graphs are plain now, and the backgrounds behind the pages are flat.
- **A PS5 in rest mode has orange lights,** as the real one does: on the home screen, in Your PS5s and when you add one.
- **Your streams:** List, Month and Totals are the pages (L1 and R1), and All, At home and PSN sift the list (L2 and R2). The bars at the top say what they are: the last 14 days.
- **The graph of a stream names its lines,** and a rough patch is one block instead of stripes. The dial no longer has bars in it. Every number is a short list, and what wasn't measured is one line under it.
- **Lists that go on say so** with a fade and an arrow at the foot, on every page.
- **With the mouse, the setting the words are about stays marked,** and so do the stream, the day and the button.
- **Adding a PS5:** Enter IP address and Search again are buttons under the PS5s found.
- **What your PS5 needs** lists the PS5's menus to open as numbered steps.
- **Feel** says what each choice does: quickest, steady or smoothest. The PC test says what it reads and that the results stay on this PC.
- **Update notes** are in two groups, new and fixed.
- **Menus with several actions have no Cancel button;** Circle, Esc or the cross closes them. Questions keep theirs.
- **Button prompts, headings, edges and gaps** line up the same way on every page, in a small window and on the TV too.

**Control Center**

- **Orange only when it matters.** A number turns orange only while the line above says the stream is breaking up, so "Smooth" never sits over a warning. The TV's stream menu does the same.
- **Simpler numbers:** one small graph, for the frame rate, here and in the TV's stream menu. Columns, gaps and button hints line up.

**Fixed**

- **The bitrate picture's "GB an hour" no longer covers "40 Mbps".**
- **Button mapping no longer tells controller players to click.**
- **Shift no longer blanks the Space key** on the on-screen keyboard.
- **Buttons no longer touch** when you add a PS5.

Checked in the built-in test pages; not tried on a PC or TV yet.

## v2.48

**The menus work with a mouse** (Windows)

- **One click chooses.** Clicking a page in Settings, a day or a stream opens it. Before, some clicks did nothing until you went to the button at the bottom of the screen, and crossing the list on the way changed the page.
- **Move the mouse and the menus become ordinary PC menus.** The focus ring and the controller's button hints leave. A Back arrow, a cross on each window, and buttons for what only had a hint come in: Undo, Every number, Compare, Save report, the months.
- **The controller or an arrow key brings the ring and the hints back.** That first press does nothing else. Circle still goes back at once, and Options still switches full screen.
- **Lists and sliders.** Values open as a list, and volume and bitrate are sliders you drag. Names and addresses are typed in a plain text field.
- **A right-click on a PS5 opens its menu.** Elsewhere in the menus a right-click no longer goes back; the arrow, Esc and the mouse's Back button do.
- **Control Center:** drag the sliders, and close it with the cross at the top right.

**Fixed**

- **Messages no longer catch clicks** meant for what's under them, even while hidden.
- **With the mouse, PSN is one click away in "Your PS5s".** A click two choices along only moved one.
- **Button mapping:** a controller press that comes in late no longer closes the choice you just clicked.

Checked with a real pointer in the built-in test pages; not tried on a PC yet.

## v2.47

- **Switching full screen no longer plays the four corners.** The window just changes size. (Windows)

Checked in the built-in test pages; not tried on a PC yet.

## v2.46

**Fixed**

- **A busy log file can't stop an update half way.** The step that swaps in the new version gave up if something held its log for a moment.

**Changed**

- **Settings no longer lists what you changed.** The "What you changed" page is gone from Settings, PSRelay, and so is the small light beside changed settings. Your settings stay as they are, Square still undoes the last change for 8 seconds, and Restore defaults still puts everything back.

Checked in the built-in test pages; not tried on a PC or TV yet.

## v2.45

**Changed**

- **The icons beside the settings move slowly enough to follow.** Each takes 1.6 seconds and starts gently; it was under half a second. Moving through the list is as quick as before.

Not tried on a PC or a TV yet.

## v2.44

**Changed**

- **Settings opens straight on its pages.** The full-screen menu of five big tiles that came first is gone, because the list on the left already does its job. Coming back lands on the setting you left. Circle goes from a setting to the list, then home. (Windows and Android TV)
- **When an update is ready, the light on the Settings gear is also on PSRelay in the list,** so you can see where to go.

Checked in the built-in test pages; not tried on a PC or TV yet.

## v2.43

**Fixed**

- **Settings, Smoothness, Overlay saves every choice.** Only the first one after opening the page was kept, so most of the numbers you ticked were lost. (Windows)
- **The light at the bottom of a settings page is softer.** It says there is more below, but looked like a bright blue strip under the last row.
- **After an update, the controller should answer sooner.** Windows checks new files the first time they run, which left PSRelay open for 22 to 36 seconds before the controller worked. That check now happens while PSRelay still says it's checking the update. It starts with the update after this one.

Checked in the built-in test pages; not tried on a PC or TV yet.

## v2.42

**Fixed**

- **PSRelay remembers again after you close it:** Messages, the "Ready for away from home?" ticks and the "Your week" card started over each time. (Windows)
- **The sleep timer keeps going through a reconnect.** If the connection dropped while it asked "Still playing?", the timer turned itself off. (Android TV)
- **Mic check closes the microphone every time.** A quick double press could open it twice and leave one on. The controller test and Your controllers no longer open twice either.
- **Button mapping opens when you connect a controller** while it waits for one. It stayed on "Connect the controller".
- **Pictures beside the settings draw 30 times a second at most,** like the backgrounds. On a fast screen they drew up to 144.
- **An update that's bigger than it should be stops with a message** instead of downloading over and over.

The sleep timer hasn't been tried on a TV yet, nor the rest on a PC.

## v2.41

**Small things that were rough**

- **Your screen stays on while you play.** PSRelay now asks Windows not to dim or turn it off during a stream.
- **Opening PSRelay twice** brings back the one that's already open.
- **Messages stay long enough to read:** the longer the text, the longer it shows.
- **The window opens where you left it,** at the size you gave it. (Windows)
- **One clock:** 12 or 24 hours as your system is set, over the game too.
- **After saving a report, its folder is one press away.** (Windows)
- **Long names no longer break in the middle,** and it's "your PS5" everywhere, never "the console".

**Settings that are easier to find**

- **Look has its own page:** colours, background, language, text size and motion, apart from PSRelay's own settings.
- **While you play** (Smoothness) holds the overlay and the Control Center's buttons.
- **Bitrate it learned:** see what your connection holds, at home and through PSN, and start over if it's wrong.
- **Restore defaults can be undone** with one press.
- **HDR says when Windows has it off** for your screen.
- **Which microphone:** choose it, and see that it hears you. (Windows)
- **Plainer names,** and the same name for the same thing on every page.
- **The keyboard opens on the letters,** and Shift is for one letter.

**During a stream, in your language**

- **The Control Center and the TV's stream menu** are in French, German and Arabic too, and Arabic runs from right to left. No native speaker has checked them yet.
- **The Control Center uses the menus' own symbols.** (Windows)
- **Create and the touchpad on a SHIELD** are sent to the PS5 as themselves, where the SHIELD mixed them up. The remote's Back still opens the stream menu.

**Under the hood**

- **Quicker reconnects:** after a drop, PSRelay skips the connection test it already did for this stream, which took 1.6 to 3.8 seconds. If that ever brings no picture, it tests again. (Windows)
- **An update that stops downloading** carries on where it left off.
- **The streaming engine is built with newer tools** (UCRT64), because the old ones are being retired.

Not tried on a PS5, a SHIELD or a second screen yet. The skipped connection test and the SHIELD buttons are the two to watch.

## v2.40

**Home and connecting tell you more**

- **Connect says which way it goes:** Connect at home, or Connect through PSN.
- **Your PS5's real model:** choose PS5, PS5 Digital, Slim, Slim Digital or Pro under Your PS5s (Square on the PS5), and its drawing matches everywhere.
- **Wi-Fi strength** beside the clock, with a warning when it's weak. Nothing shows on a cable. On a TV it needs Android 10.
- **A light on the Settings gear** while a new version waits.
- **Dim at night** (Settings, PSRelay): from the hour you choose until 7 in the morning, the menus get darker and warmer. The stream never changes.
- **When a connection fails, the picture shows where it stopped:** this PC, the router, a VPN, PSN or the PS5, or a sign for "busy", "needs a PIN" and the others. When PSRelay doesn't know, the line is simply broken in the middle.
- **Reconnecting has a dial** that counts down to the next try.
- **A different tip each time you connect.** Rest mode help shows where the PS5's power button is.

**Your streams say more** (Windows)

- **Where a rough stream likely went wrong:** this PC, your Wi-Fi, the internet or the PS5's own Wi-Fi, lit orange on the way to your PS5, with one thing to try. Nothing shows when the numbers don't point at one place.
- **Every minute of the graph:** move up to it, then Left and Right. Cross jumps between the worst and the best minute.
- **Did a changed setting help?** The next summary compares it with the stream before, on the same PS5 and the same route.
- **Month:** each day green or orange. Open a day to see its streams.
- **Totals:** home against PSN, and your records.
- **Compare two streams:** Triangle marks one, then move to another.
- **Your week:** on Mondays, last week takes the last stream's place on home until you open it.

**Settings you can trust, and a look that's yours**

- **What you changed** (Settings, PSRelay): every setting that isn't how PSRelay came, with a small light beside it in the pages. Cross puts one back.
- **Undo:** for a few seconds after a change, Square puts it back.
- **Simple or Full settings:** Simple keeps the ten that matter most.
- **How much Quality can download in an hour,** and where your Feel settings sit between quickest and smoothest.
- **Text size, High contrast, Glow and row spacing,** and five more app icons that match the colours.
- **Good, fair and poor differ in shape** as well as colour: a dot, a triangle and a square.

**Try your controller and microphone before you play** (Settings, Controller and sound)

- **Controller test:** press anything and it lights up on the drawing. It shows how far the sticks and triggers go, and where the sticks rest when you let go.
- **Stick rest zone:** hides a stick that drifts, on Windows and Android TV.
- **Your controllers:** each one connected, with its battery, and which you used last.
- **Vibration and Trigger strength:** weak, medium or strong. The PS5's own setting still counts when it is weaker. (Windows)
- **Light bar:** your own colour on a DualSense while the game sets none. (Windows)
- **Sound balance:** Night makes quiet sounds louder and loud ones softer, Voices lifts speech. (Windows)
- **Mic check:** bars move with your voice. Nothing is recorded or sent. (Windows)
- **Button mapping draws every change** on the controller, and button hints can be outlined, filled or named.

**Setting up, and help with pictures**

- **The three things you need** are ticked on the first page as they are found, the PS5's own menus are drawn on the way to its code, and the code has a box for each digit.
- **Help** (Settings, PSRelay): pick the picture that looks like your problem and see what to try first. It also has what your PS5 needs, a check for playing away from home, and the messages of the last seven days.
- **Wi-Fi where you sit:** the signal as you move around, and the quality it can carry. (Windows)
- **An update says what it brings** in short lines, and the first start after it shows what's new. About has the version, the licences and the project page.

**During a stream** (Windows)

- **Quality in one press:** Balanced, High or Best as three cards.
- **Choose five of the Control Center's eight buttons** (Settings, Smoothness, Control Center buttons).
- **Sleep timer:** ends the stream in 30, 60 or 90 minutes, and asks first.
- **End and rest:** a third answer to the End stream question, which also puts the PS5 in rest mode.
- **Mark this:** press it when something looks wrong, and the stream's graph shows where.
- **Sound:** move it to the next speaker, headphones or controller without leaving the game.
- **The overlay is yours:** which numbers, which corner and how big (Settings, Smoothness, Overlay).
- A volume bar, "Steady again" when the connection is back, a notice when the laptop's battery is low, a drawing when the PS5 hides a cloud game or film, and once, where to find the Control Center.
- **The taskbar icon fills** while PSRelay wakes the PS5 and connects.

**Android TV**

- **The stream menu shows four numbers** with their last minute: frame rate, delay, bitrate and frames lost.
- **The same End stream question,** with End and rest, the overlay, the sleep timer, an orange edge when the connection is weak, and a battery notice (Android 12 and newer).
- **Your PS5s on the TV's own home screen:** a card for each, which connects.
- **With only the TV's remote,** the prompts show OK and Back, and holding OK opens the options.

**French, German and Arabic**

- **Language** (Settings, PSRelay): the menus in Français, Deutsch or العربية, on Windows and Android TV. Arabic turns the whole page from right to left, and Left and Right on the controller follow.
- The Control Center and the TV's stream menu stay in English for now.
- No native speaker has read the translations yet.

**Steadier pop-ups:** changing something inside a pop-up no longer plays its opening again.

Checked in the built-in demo, with automatic tests and with the Android build. Not tried on a PS5, a TV or a real controller yet.

## v2.39

**The menus, checked item by item**

Every menu was opened at four window sizes, from a small window to a TV, and watched frame by frame. This is what was wrong:

- **Chip, Joystick and Coil look alive.** Their pictures were drawn fully lit, so the light moving over them hardly showed. The picture is now dim, and the light brings out each part it passes.
- **The focus light fits its item.** Its corners now run parallel to every row, tile and button, and lists no longer cut it off at their edges.
- **PSRelay no longer stops at the opening S** on a PC with Windows' animation effects off. That Windows setting now only decides how Reduce motion starts; after that, Settings, PSRelay, Reduce motion decides.
- **Nothing sticks out:** Colour and Look on this network on the TV, and the bars beside a stream in a small window, stay inside their rows.
- **Nothing shows through:** the button mapping page and Your PS5s cover the titles behind them.
- **Every word is readable:** the question about sharing logs shows all of what is sent (part of it was under the buttons), the help for waking a PS5 keeps its text and OK on screen in small windows, and Choose your PS5 fits one row.
- **Steadier details:** button hints no longer leave a second symbol behind for a moment, the controller notice opens with a closed edge and sits in the top bar in small windows too, the rings around your PC are whole, and the light across Connect is softer.

## v2.38

**More of PSRelay moves, and pictures beside the settings**

The same rules as v2.37: each movement says something, a press never waits for it, Reduce motion turns it off, and nothing here runs while the game is on screen.

- **A picture beside each setting** shows what the choice does: bitrate as light flowing from the PS5, sharper scaling, frames arriving, reconnecting, and so on. It plays once and stops.
- **Starting:** the opening S stretches into the way to your PS5. The first time, light draws the way from your screen to it, and a dotted line shows where your first stream will go.
- **Home:** the way lights up when your PS5 is found, a sweep of light crosses Connect, the PS5's lights sink when it goes to sleep, and home wakes up item by item after a rest.
- **Your PS5s** opens out of its button and folds back into it. The PS5 you choose walks over to home, a new one slides in, and a card turns over to rename or remove it.
- **Adding a PS5:** pages follow the steps, a box for each digit of the code, an address that lights up part by part, a light round Sony's page while you sign in, and two halves of a link that meet when pairing works.
- **Connecting:** the wake signal travels to the PS5, tips change every eight seconds, the ring turns orange past the usual time, and a bar drains until the next try. When a connection fails, the step that failed flares.
- **After a stream** the result fills up: its bars, the dial, the last two weeks. Every number unfolds from the main four, and your longest smooth stream says so.
- **The stream graph:** move onto it, and Left and Right go through it minute by minute.
- **Settings:** the light beside a page slides to the next one, pages open out of their tile, numbers roll, a value you are choosing lifts, Cancel springs it back, and the edge glows when there is more below.
- **Button mapping** lights each button you press on the drawing, and a ring shows the one you are changing.
- **Updates:** the S fills with light as one downloads, what's new arrives line by line, and the version number lights up once afterwards.
- **Backgrounds:** a new one, **Night city**: far lights out of focus, drifting. The tile you are on plays, one background melts into the next, a new colour washes across, and Ripples answers where you press. They slow down behind pop-ups and while home rests, which also uses less of your PC.
- **Notices** open from a dot of light, the one before moves up, and a warning pulses once.
- **Android TV:** the menu over the game slides in, and the icon of the row you land on lifts.

## v2.37

**The menus move**

Each movement shows what changed or where something came from. All of it is short, a press never waits for it, and Settings, PSRelay, Reduce motion turns it off. Nothing here runs while the game is on screen.

- **Moving around:** the focus ring glides to the next item, a setting's symbol wakes up when you land on it, and Settings pages come in from the side you're heading to.
- **Choosing:** switches slide, the signal bars on Quality fill up, and a new Colour goes out over the page from its dot. Pop-ups grow out of what you pressed and fold back into it.
- **Button hints** dip and light up in their own colour as you press them.
- **L1 / R1 on home** slides one PS5 out and the next one in.
- **Connect** stretches into the connecting steps, and the Wake step's light breathes while a PS5 comes out of rest mode. On home, a PS5 that turns on lights up.
- **When a connection drops,** the line to the PS5 breaks, and it reaches out again with each new try.
- **Streams:** the graph draws itself while the numbers count up. Leaving the summary shrinks it into the last stream's line on home.
- **Adding a PS5:** rings go out while PSRelay looks, the PS5s it finds light up one by one, the code drops in digit by digit, and a tick draws itself at the end. Removing one slides it away.
- **A controller that connects** while home is open is drawn in light in the middle of the screen. Any press skips it.
- **Settings pictures:** the drawn controller shakes, tilts or lights its microphone to match the setting, and the frames on Feel run along their lanes for five seconds.
- **Button mapping** draws the line to the button you pick, and a light runs between two buttons that swap jobs.
- **Updating** shows an arrow dropping into its tray, then a tick when you have the latest version.
- **Opening PSRelay** draws your PS5 in light, then the menu comes in around it.
- **Connect wakes the background:** it runs faster and the waves rise for a moment. A ring closes round the seconds over the time your PS5 usually takes.
- **With Chip, Joystick or Coil** the background takes the drawn PS5's place on home, so the two never overlap.
- **The top bar:** only the clock's changed digits roll over, and a battery that gets low drains to its new level and blinks twice. Low is orange now, not red.
- **Pictures beside more settings:** bars for Volume, a sun for HDR, a line that wipes Sharpness across one picture, and Shape stretches from one choice to the other. More settings unfold and fold away.
- **Restore defaults** lists what went back, one after another.
- **Your streams:** one stream's graph bends into the next, and a rough patch lifts its minutes out.
- **Test this PC and connection** has a needle that swings while it measures, then its three dials fill up to your results.
- **Full screen** sends four corners out to the edges, a new app icon turns over like a coin, and on Android TV the sign-in code builds up square by square and folds into a tick.
- **Your PS5s:** Home or PSN draws the way there, straight or over the globe. A new name writes itself on its card, and a name too long for the card slides past while you are on it.
- **Frame rate and Colour have pictures:** the same ball moved 30 or 60 times a second, and Vivid spreads out from the middle.
- **Backgrounds** open from their tile to the whole screen when you choose one. Holding a direction gives the focus ring a tail of light, and "Saved" writes itself.
- **While PSRelay reconnects,** the tries left are lights, and one goes out with each that failed.
- **A controller that disconnects** goes dark from the edges in, a saved report drops into its folder, and closing PSRelay folds the screen into a line of light.
- **Fixed:** the steps on the test and phone sign-in pages showed each number twice.
- **The home screen rests** after three minutes without a press: only the clock and your background stay. Any button brings the menu back, and that press does nothing else.

## v2.36

**The game list is gone: home is your PS5 again**

- **Home shows one thing: your PS5,** its name, whether it's on or in rest mode, how long it usually takes, and Connect, already picked. Your last stream stays in one line underneath. This is the same on Windows and Android TV.
- **Removed with the list:** the row of games, All games, the game options, opening a game for you, and the game's cover art behind the home, connecting and summary screens. PSRelay no longer presses any button on the PS5 by itself, and no longer reads your PSN trophy list.
- **What the list saved is deleted** the first time this version starts: game names, trophies and cover art.
- **Your PS5s** is the button top left. Up on Connect opens it too, and L1 / R1 still switch PS5.
- **The pictures beside Sharpness, Colour and Shape in Settings** used your last game's art. They now use a drawn scene, so they show for everyone.
- **A new picture of your PS5:** a glowing outline drawn from the console's real measurements, with a DualSense in front. Its lights are blue once a PS5 is set up, and off on the first start page and beside PS5s you haven't paired yet. It is on home, connecting, reconnecting and pairing, and the small PS5 icons match it.
- **The same controller drawing** is on Button mapping and in the "controller connected" notice.
- **Connecting** keeps the PS5 where it is on home, and its lights rise with each step. The controller lights up last.
- **When a connection drops or fails**, you see this PC (or TV) and the PS5 with the line between them broken.
- **Microphone, DualSense features and Motion controls** show the controller with the part they change lit up.
- **The home network question and the sign-in page** have a picture of what they set up.
- **A new look for every menu**, lit like the console. What you're on has a glowing ring in your colour instead of white, and what you've chosen has a thin outline.
- **A symbol for every setting**, new symbols for the Settings pages, the battery, full screen and Settings, and signal bars on the Quality choices.
- **Button hints** show L1, R1, L2, R2 and Options in their real shapes.
- The connecting steps, the stream graph and On / Rest mode are thin lights, and pop-ups have a lit edge.
- **A new app icon:** an S that runs from one point to another, with a lit line. The three finishes are now Night, Black and Paper. If you had Blueprint you get Night, and Midnight becomes Black.
- **The Control Center and the Android TV stream menu** have the new look too: a light blue ring on what you're on, lit meters, and a tint instead of solid blue or red.
- **The Bitrate setting** is a lit slider with a round knob, and a light marks the Settings page you're on.
- **Your streams** show bars beside each result, and symbols on the four main numbers.
- **When a controller disconnects**, its picture in the notice goes dark.
- **Home shows the way to your PS5:** this PC (or TV), the PS5 and the line between them, with how it's reached and the last delay. With two PS5s, the other one waits at the edge.
- **Your PS5s** are cards with their picture. "Connect to" is now one row, for the PS5 you're on.
- **Settings opens on four big tiles.** Circle in a page goes back to them, and Circle there goes home.
- **A dial says how a stream went**, on its summary and in Your streams, which now starts with your last two weeks. The PC check shows dials for graphics, Wi-Fi and delay.
- **Colour and App icon** show each choice as a picture. Before your first stream, home has a sketch of where it will appear.
- **PSRelay starts on its S lighting up.** With Reduce motion on, this screen is skipped.
- **Performance overlay (Windows):** Top is a slim bar in the middle with frame rate, delay, bitrate and a light for the connection. The rest of the numbers are in Side, one to a row.
- **A weak connection shows as a thin orange edge** along the bottom of the picture, with a few words at first (Windows). It means frames were lost on the way in at least 2 of the last 10 seconds.
- **A low controller battery** shows a notice during the stream, once at low and once at almost empty (Windows, on Bluetooth).
- **Control Center:** symbols on the four live numbers, and your controller with its battery as five lights. Controllers only report four levels, so it says Full, Half, Low or Almost empty instead of a percentage.
- **End stream opens a question** with how long you've played and your last minute. Keep playing is picked, so pressing Cross twice no longer ends the stream, and the question no longer closes by itself after 3 seconds. Android TV keeps its own two-step End stream.
- **Fixed:** some choices in Settings were cut off in a window about 1280 wide.
- **A full screen button** sits beside the Settings gear on Windows, and the button hints now say that Options does the same.
- **The controller battery shows only on Bluetooth.** On a cable, or with no controller, that space stays empty. Controllers that Windows runs as Xbox pads don't say how they're connected, so theirs stays hidden; on a TV it needs Android 12.
- Checked in the built-in demo at laptop, small-window and TV size, not on a PS5 or a TV.

## v2.35

**The Control Center is easier to read**

- **The game turns to frosted glass while the Control Center is open,** so menus, subtitles and other text from the PS5 no longer mix with its words. It fades in and out with the menu, keeps the game's colours, and holds bright scenes down so the words stay readable over a white picture too.
- **The menu is lighter:** its tiles are clearer glass, and the heavy black behind the lower half is gone.
- **While you change Sharpness the game stays clear,** so you can see what it does, and for 2 seconds after.
- **It takes less drawing than the normal picture with FSR,** because the blur replaces upscaling and sharpening while the menu is open: 29 ms a frame against 75 ms on a software renderer at 1080p. Not measured on a real graphics chip.
- **The Android TV stream menu is unchanged:** its panel is nearly solid, so the game's text doesn't show through it.
- Untested on hardware.

## v2.34

**New backgrounds and colours**

- **Eight new animated backgrounds** in Settings > PSRelay > Background: Glow (soft light folding over itself), Tide (a rolling sea of small lights), Big shapes (small neon crosses, circles, triangles and squares that light up together as one giant symbol after another), Ripples (the same symbols, with rings of light spreading through them), Signal (broken rings with a pulse travelling out), and three rendered in 3D in each of the six colours: Chip (a processor sending beads of light out along its circuit board, in the spirit of the PS5 Pro's own background), Joystick (the controller's stick up close, with ripples of light around it) and Coil (a copper power coil with current chasing round it). They stay dim on the left, where the words are.
- **Waves is the original animated background,** unchanged in Blue, and new installs start with it.
- **Midnight, Ocean and Carbon are gone.** Midnight and Black looked almost the same, and Ocean and Carbon ignored your colour. If you used one of them, you now have Black, which doesn't move either.
- **A colour now changes the whole page,** not only a few highlights: the dark behind the menus takes a tint of it, and the backgrounds are lit with it.
- **New set: Blue, Teal, Violet, Rose, Bronze and Silver.** Green, Orange and Red looked like the app's own Good, Warning and Error marks, and white words on most of the old colours were hard to read. They move to Teal, Bronze and Rose. Blue is as it was.
- **The background picker shows real previews** in your colour.
- Nothing runs while you stream, as before, and Reduce motion holds any of them still. Untested on hardware.

## v2.33

**A crash now says where it happened**

- **If the streaming engine crashes, its log says what went wrong and where in the code.** Before, the log just stopped, so there was nothing to fix it from. PSRelay reconnects as it did, without waiting for Windows' own crash handling.
- **Android TV: if PSRelay dies during a stream, the next start notices** and records how it ended (a crash, not responding, or Android needing the memory). Those logs were lost before.
- **Nothing private is in it.** There is no copy of the app's memory, which could hold your PSN sign-in: only file names, positions in the code and error codes. It is sent with the stream's logs only if you chose to share them, and the sharing page now says so.
- Tested with forced crashes on a Windows PC and an Android TV emulator in the build checks. No real crash has been caught yet.

## v2.32

**Android TV: smoother motion**

- **The TV's refresh rate now fits the game.** A TV running at 50 or 24 Hz can't show 30 or 60 frames a second evenly, so camera pans stutter. PSRelay now asks such a TV for 59.94 or 60 Hz while you stream, at the same resolution, and the TV's own rate comes back afterwards. The screen may go black for a second or two as it changes, usually while the stream is still connecting. It keeps that rate through a reconnect.
- **A TV already at 60 Hz sees no change,** because 30 and 60 fps already fit. On Android 12 and later, PSRelay follows the TV's "Match content frame rate" setting: only Always allows a change that blanks the screen.
- **FSR turns itself off on a box that's too slow for it,** as on Windows: after about 3 seconds in which drawing took more than 80% of the time each picture has. A short message says so, the picture doesn't stop, and your setting is kept for the next stream.
- **The stream log now shows** the TV's refresh rates, the one in use, and how long FSR takes for each picture.
- Untested on hardware.

## v2.31

**Android TV: smoother dark scenes with FSR**

- **Dark skies and shadows show fewer bands on the TV.** With Sharpening & scaling on FSR 1.0, faint steps in dark gradients were sharpened along with the picture. The TV now smooths them first, as Windows has since v2.20. Edges and texture are left alone, and there's no new setting.
- **Measured on four dark film clips, not on a PS5:** at 1.5 and 4 Mbps, the visible-banding score (CAMBI, where about 5 is annoying) fell from 4.1 to 0.4 on average, and the overall quality scores didn't change. Large soft blocks, where the PS5 sent too little detail, are still there: no filter can bring that detail back.
- **Windows is unchanged.** Five extra filters were tried there on the same clips and none was worth its drawing time.
- Untested on hardware: needs a stream on the TV with FSR on, checking a dark scene and that the log still shows the full picture rate.

## v2.30

**A cloud game on the PS5 no longer crashes the stream**

- **PSRelay stays connected when the PS5 won't share its screen.** The PS5 blocks Remote Play from showing cloud games and some video apps, and tells the app so. PSRelay didn't handle that message: the streaming engine crashed the moment a cloud game started, and crashed again on nearly every reconnect while the game was open (23 Dec logs). The same gap was in the Android TV app.
- **It says what's happening instead.** A note at the bottom of the picture says the PS5 is blocking it, until the PS5 allows it again (a short message on Android TV). If the PS5 stops sending video meanwhile, PSRelay keeps the connection for as long as the PS5 still answers through PSN. If connecting fails while the PS5 is blocking, the failed screen says that too.
- **The cloud game itself still can't be shown:** the PS5 decides that. The controller stays connected, so on Windows the PS button should take you back to the PS5's home screen.
- Untested on hardware: needs a PS5 with a cloud game open, connecting before and after it starts.

## v2.29

**Bug fixes from reading the whole code**

- **Auto bitrate climbs once per stream.** Closing PSRelay after a stream counted the same stream again, so the learned rate rose another step or more each time, without the line having shown it could carry it.
- **A reconnect through PSN no longer gives up at the first failed sign-in renewal.** If Sony couldn't be reached for a moment, which is common right after a drop, the stream ended for good. Now that counts as one failed try, and PSRelay tries again.
- **The connecting screen can't get stuck.** An unexpected error, or a web page from a hotel's Wi-Fi in place of Sony's answer, left it up with no message. "Checking for updates" could stick the same way.
- **Your settings and consoles are safer.** If another program held the settings file as PSRelay started, the next save replaced it with defaults. PSRelay now tries again, and keeps a copy before it replaces a file it couldn't read. A damaged file no longer stops PSRelay from starting.
- **Two settings changed quickly are both kept.** A change made while the last one was being saved could be undone.
- **Check hardware works on Windows in other languages,** where one accented letter could empty its results.
- **Signing out of PSN clears that account's games from home,** on Windows and Android TV. Signing out while PSRelay is renewing the sign-in no longer signs you back in.
- **The summary appears before the stream's logs are packed,** which took seconds after a long stream.
- **Less work while streaming:** the frozen-window check, twice a second, no longer lists every program on the PC.
- **Old update downloads are deleted.** Each update left its files behind.
- **Android TV: ending a stream can't hang on the sound decoder.** A sound frame it had no room for left a lock closed, and ending the stream waited for it.
- **Android TV: the sound comes back when the TV's audio output changes** during a stream, for example when a soundbar or headphones connect. It stayed silent until the next stream.
- Untested on hardware.

## v2.28

**Android TV: leave the stream for a moment and come straight back**

- **Your stream waits 60 seconds when you leave PSRelay.** Pressing Home, which is also what the PS button does on a SHIELD, used to end the connection, so coming back meant connecting again (about half a minute through PSN). Now the connection stays open for a minute: open PSRelay again and the picture returns with a fresh keyframe. A short note says so when you leave.
- **While you're away** the sound stops, every button and stick is let go, and no picture is decoded. The game keeps running on the PS5, and the video keeps arriving, so the stream still uses your connection for that minute.
- **After 60 seconds** the connection ends, and opening PSRelay shows the reconnecting screen and connects again (Circle cancels). If the connection drops while you're away, you come back to the reconnecting screen.
- **Opening PSRelay from the TV's home screen always returns to the running stream.** If PSRelay had been opened from the installer after an update, it could put a second home screen on top.
- **A controller that connects or disconnects no longer restarts the stream screen.**
- Untested on hardware: needs a stream on the TV, at home and through PSN, leaving with PS and coming back before and after a minute.

## v2.27

**PSRelay says when a VPN is in the way**

- **When a connection through PSN fails and this PC is on a VPN, PSRelay now says so** and asks you to turn the VPN off, on the reconnecting screen after the first failed try and on the failed screen. Before, it blamed "a router or firewall" or gave no reason. In the stream logs, none of the 20 connections made through a VPN on 20 and 21 December reached a picture, while 21 of 24 daytime connections on plain Wi-Fi did.
- **VPNs are recognised whatever their adapter is called.** PSRelay went by the adapter's name, so some VPNs were logged as a cable. It now asks Windows whether there is a real network card behind the adapter, and checks again on every retry, in case you turned a VPN on or off.
- Windows only. Untested on hardware.

## v2.26

**New menus: your last game first**

- **Home opens on the game you played last,** with its art across the whole screen, so Cross plays it. The rest of your games follow in the same row, and your last stream sits under them.
- **Your PS5s have one panel.** Press Up from the games to switch PS5, rename or remove one, or add another. This was split between the home screen and Settings.
- **Connecting, reconnecting, a failed connection and the summary after a stream share one design.** The message, steps, numbers and buttons stay in the same places. When a connection fails, the step that stopped turns red.
- **The Control Center leaves the top of your game clear,** and the game behind it is no longer blurred. One line says whether the stream is smooth, above frame rate, delay, bitrate and lost frames. If the stream is breaking up, it opens on Bitrate with the next lower step ready: Cross applies it and reconnects.
- **Settings has four pages instead of six:** Picture, Smoothness, Controller and sound, and PSRelay. Rarely used settings sit behind "More" on their page. Your settings are kept.
- **A shorter first start.** PSRelay goes straight to adding your PS5, and asks about sharing stream logs after your first stream.
- **Android TV** gets the new home, PS5 panel, connecting screens and Settings. Its in-stream menu is unchanged, and it still has no stream summary or history.
- Untested on hardware.

## v2.25

**Bitrate up to 100 Mbps**

- **The Bitrate setting now goes up to 100 Mbps** (was 50), in Settings > Streaming > Picture tuning and in the Control Center: 15 to 50 in steps of 5 as before, then 60, 70, 80 and 100. The PS5 takes far more than 50 at 1080p. It reports a target of about 97% of what it's asked for (asked 40, it said 38.8 in every stream log we have), and other people's tests saw 63 Mbps at 65 and 97 at 100, with a cleaner picture.
- **Why it matters:** in the 19 Dec logs the PS5's encoder used 25 to 34 Mbps in busy scenes against its 38.8 target, so the old cap was also capping the picture. Quiet or dark scenes still use what the PS5 thinks they need: a higher Bitrate gives the busy scenes more room, and it can't make a still scene spend more.
- **The Best preset asks for up to 80 Mbps** (was 50). With Auto bitrate on, a connection that can't carry it steps down after a drop, to near what it really carried. High (40) is still the default, and nothing changes for anyone who doesn't pick a higher rate. If you used Best before, Settings now shows Custom at 50: pick Best again to get 80.
- **Auto bitrate asks for exactly the rate it chose,** also between the menu's choices (95 after a drop at 100), and the Control Center steps from there to the next choice up or down. The summary's "Set bitrate" button offers one of the menu's choices, so it saves what it says.
- **Android TV** takes the same steps.
- Untested on hardware: needs a PS5 stream at 60 to 100 Mbps, at home and through PSN, checking the PS5 target in the log and that the line carries it.

## v2.24

**Button mapping on Android TV, and drawings for DualShock 4 and Xbox pads**

- **Android TV has Button mapping.** Settings now has a Controller category on the TV with the same page as Windows: press the button you want to change and it lights up on the drawing, then pick what it sends. Whatever sent that job takes the old one, so nothing is lost. Saved per controller, and applied in the stream after the key table, so the Cross and Circle swap setting still works first. The page only listens on the home screen, never during a stream, and the remote's Back button still leaves it.
- **PS and the touchpad stay with the TV.** The TV keeps PS for its own Home screen and sees the touchpad as a pointer, so those two rows say so and can't be picked. You can still have another button send PS or the touchpad (the page says first that the button's own job then goes to no button), for example Create sending the touchpad click.
- **DualShock 4 and Xbox-style pads get their own drawing** (our own line drawings, no maker's art or logo), on Windows and the TV. Other pads keep the full-width list.
- The list no longer repeats a key's name next to its key (it was "L1 L1"), and the choices scroll on the TV so the last row never runs off the page.
- The stream log's button lines now say what a mapped button sends.
- Untested on hardware.

## v2.23

**The controller works from the start, and small windows look right**

- **The controller answers as soon as the window opens (Windows).** PSRelay used to start reading the controller only after the page had finished loading, and loading the controller drivers then took a moment more, so after opening the app the controller did nothing for a few seconds. It now starts reading with the window, in parallel. Presses are handed to the page by their own thread, so a busy page never stalls the reader, and the app log now says how long the reader took and when the controller was found. This is the likely cause, but it hasn't been timed on the laptop yet: the new log lines will show it.
- **The game row scrolls to its last game.** The row grew as wide as all its games, so it never scrolled and moving right went past the window's edge. It now stays as wide as the screen and keeps the focused game in view, on Windows and Android TV.
- **The game art panel no longer sits over the game row.** It is now part of the home screen: level with the console cards, sized to end above the game row, and the console row and title stop before it. When the screen slides down to the games it fades rather than leaving a sliver under the top bar, and a window too small for it leaves it out.
- **Small windows:** the "controller connected" note moves under the top bar instead of covering its status, and Settings gives its list more room so labels like "Video codec" stay on one line.
- **Android TV stream history:** the list now scrolls inside the page (its last streams used to run past the page's foot), and the 30-day summary fits.
- Lists that scroll keep the focused item's ring in view. The screen test now also runs in a 960 x 570 window and fails if the focused item is cut off by its row or list, or if the art panel overlaps the game row.
- Untested on hardware.

## v2.22

**Stream engine: two freezes from the 13 Dec audit (Windows)**

- **The stream no longer stalls when PSRelay's window is busy.** The engine writes its log lines (stats, Control Center events) to PSRelay, and PSRelay passed each line to its window on the same thread that read them. When the window was slow to answer, nothing read the engine's output; once that filled up, every engine thread that logs (drawing, controller, network) stopped at its next line and the picture froze. Reading is now separate from handing lines to the window, which keeps their order, and the engine's last lines still arrive before PSRelay acts on an exit.
- **The Control Center opens on a frozen picture.** It's drawn over the picture, and the picture was only drawn when a new frame arrived, so on a frozen stream (exactly when Reconnect and End stream matter) Options opened a menu nobody could see. With no new frame for two frame times, the last picture is now drawn again under it. A live stream draws exactly as before, and a frozen stream still reconnects on time with the menu open.
- Audio sync was looked at too: replaying 13 real stream logs through the cushion code showed it averages about 51 ms against its 40 ms floor, and every faster way of easing it saved at most 6 ms while raising the chance of sound dropouts. It's left as it is.
- Untested on hardware. The engine CI now freezes a test stream and checks the Control Center is drawn over it, with and without frame generation.

## v2.21

**App audit fixes (18 Dec)**

- **End stream answers right away during a reconnect.** Starting the engine again through PSN can renew the sign-in over the internet, which takes a few seconds; End stream used to wait for it. It no longer does, and an engine that finishes starting after End stream is stopped.
- **No admin prompt on every Connect** when a network MTU is set: PSRelay now changes the adapter only when its MTU differs.
- **Leftovers removed:** the hidden old Control Center window and the code from when chiaki-ng streamed (chiaki-ng only pairs consoles now). An unknown upscale value in an old config now falls back to FSR, the default.
- **Updates:** an empty checksum file is refused instead of crashing the update.
- **Android TV:** reconnect rules moved into one place with their own test, pairing keys stay out of Android backups, and a failed session start frees its hole-punch session.
- The first page and README say plainly that the log upload key is inside the app.
- The streaming engine itself is unchanged in this release. Untested on hardware.

## v2.20

**More detail in dark scenes (Windows)**

- **Keep 10-bit on a screen without HDR.** With Video codec set to HEVC HDR, a new setting, "On a screen without HDR", decides what happens when Windows' Use HDR is off. Ask for SDR (the default, as before) asks the PS5 for 8-bit SDR. Keep 10-bit still asks for HDR and converts it to SDR on this PC. In a side-by-side on a laptop, 8-bit turned the texture in dark areas into smeared blocks, and 10-bit keeps it. The picture has a little less punch, so it's a choice and stays off by default.
- **Debanding in Sharp and FSR.** Only Enhanced had it before, so dark gradients could look blotchy in the default FSR mode. There's no added grain, so FSR's sharpening has nothing extra to sharpen.
- Untested on hardware: needs a PS5 stream on the laptop with HEVC HDR + Keep 10-bit, and the drawing time checked with debanding on.

## v2.19

**Android TV: a log of what each controller button sends**

- **Each button's first press in a stream is now logged** on the TV: Android's key name, the raw code from the controller, whether it came from the controller or the remote, and what PSRelay does with it (which PS5 button, or the stream menu). On the NVIDIA Shield the DualSense's PS button leaves the app, Create opens the stream menu and the touchpad click reaches the PS5 as Create, and this log shows exactly what the TV sends so the fix can map each button right.
- **Leaving the app mid-stream is logged too**, because the Shield turns the PS button into Home and no app sees it as a button.
- A touchpad click that arrives as a pointer click (not a button) is logged once as well.
- The log-sharing page now says the TV's logs include the first press of each controller button. Nothing else changes: the buttons work as in v2.18. Untested on hardware.

## v2.18

**Button mapping, around a drawing of your controller (Windows)**

- **A full page with a DualSense drawing.** Settings > Controller > Button mapping now opens a page with a line drawing of the pad on the left and every button on the right, each next to what it sends. The drawing is PSRelay's own (no Sony artwork or logo).
- **Press to find.** The page listens as it opens: press any button, D-pad and shoulders included, and it lights up on the drawing with a callout while its row takes focus. That first press only finds the button, so a wrong one does no harm, and nothing times out any more (the 8-second bar is gone). Square finds another button.
- **Then pick what it sends.** Cross opens a grid of choices grouped by area of the pad. The button that already sends your choice shows on the drawing first, because the two swap so no job is lost. Changed buttons say "Changed" in the list and get a blue dot on the drawing. Restore default layout is a real button that asks first.
- **The list now reads the right way round.** It used to read per PlayStation button, so after a loop of three or more changes every row pointed the wrong way. It now reads per physical button, with a test for the three-way loop.
- **PS while listening:** it stays as it is so it always reaches the console. The page now says so and keeps listening, instead of the press going nowhere.
- **The press that finds a button no longer also acts on the menu.** It used to reach the menu as well (Circle could go back).
- DualShock 4 and other pads get the same list at full width until they have their own drawing. Android TV mapping comes after the TV button fixes. Untested on hardware.

## v2.17

**Picture pipeline audit fixes (decoder, frame generation, FSR)**

- **Smoother pacing on jittery Wi-Fi:** when a newer frame arrived while one was being paced, the newer frame kept the old one's arrival time. The next frame then looked a frame late, so the jitter measure (and the pacing delay with it) slowly grew, and frame generation skipped its next in-between picture. Each frame now brings its own time.
- **Weak graphics chips step down once:** when drawing can't keep up, FSR now goes straight to "off". It used to go to "sharp", which costs more than FSR on integrated graphics, so the stream stuttered for another 3 s and showed a second notice. The step-down rule now has its own test.
- **No display-driver calls on the drawing thread:** with frame generation on, the screen's refresh rate is now read by the window (on screen changes and every 5 s), not by the thread that draws the picture.
- **Android TV: one keyframe ask per loss burst.** Its three keyframe triggers (decode queue, input drops, recovery) each had their own 2.5 s timer, so one burst could ask up to three times. They now share one slot, as on Windows.
- **Android TV: a sharper FSR picture.** The copy pass before FSR blended neighbouring rows (the decoder's 1088-row buffer plus Android's edge crop). It now takes whole rows.
- **Android TV** uses the Windows engine's own decode-queue rule instead of a hand-made copy (a test checks they match), and two unused drawing helpers are removed.
- Found by the ponytail-audit skill. Untested on hardware: needs a PS5 test on Windows with frame generation and on the TV with FSR, ideally on a lossy line.

## v2.16

**Engine audit fixes (stability, no picture changes)**

- **Stopping through PSN:** PSRelay now gives the engine 10 s (was 5 s) to close the PSN session before it is ended, so the next PSN connect isn't refused because the old session was still open.
- **Stopping while pairing through PSN:** a stop pressed while the PS5 pairing step failed was undone by its retry, and the engine could exit without closing the PSN session. A stop now always wins.
- **Keyframes after loss:** a frame the decoder rejects no longer asks the PS5 for a keyframe by itself. That ask skipped the tuned wait while packets were still being lost and used up the 2.5 s slot, so the better-timed ask was dropped. All asks now go through the same rules the loss replay tests.
- **Reconnect and End stream answer at once** while a broken engine is being stopped or a new one started (the watchdog no longer holds its lock during either).
- **Session history** is written to a new file and swapped in, so a crash or power cut mid-save can't wipe it.
- **Control Center:** while it's open, only the rows whose numbers changed are drawn again and uploaded each second (it was the whole screen, about 9 MB).
- Small per-frame trims (one minimised-window check a frame, faster GPU pass bookkeeping), and dead code removed (the old 2K/4K step-down, an empty helper, an error rule that could never match). The STATS line still has out_h (always 0).
- New tests: the decode-queue drop rule, keyframe asks only through the replayed rules, the PSN quit wait against the engine's limit, the watchdog's lock, history saving and the error rules.
- Found by the ponytail-audit skill. Untested on hardware: needs a PS5 test through PSN (stop and reconnect), and with packet loss.

## v2.15

**Night relay, part 3: the screens that were still in the old look**

- **Connecting** is redone in the new look: a plain dark background instead of the blue glow, round step icons joined by the dashed relay link, the current step ringed in blue and the last one in amber, and a solid progress ring. The line under the title says the step and "Step N of M" together.
- **A failed connect** ends with a "Try this" tile that says what to do next.
- **Home:** the art panel also shows when a console is focused (its first game), console cards are solid instead of glass, and with no consoles the page says "No consoles yet" and what pairing does.
- **Pairing** shows "What happens next" as three steps beside the sign-in step.
- **Sentence case everywhere:** the last buttons and prompts in title case ("Try Again", "Add Console", "Full Screen" and about 60 more) now match the rest of the app, and "&" in section names is "and".
- **Control Center:** the dock of round buttons is as wide as the tiles above it, so Down from a tile lands on the button right under it.
- **Android TV:** the stream menu is a solid panel on the left with the game still visible on the right, in the same colours as the rest of the app.
- Untested on hardware.

## v2.14

**Night relay, part 2: every screen in the new look**

- **Home:** the focused game's art sits sharp in a panel on the right instead of a blurred wash behind everything. A small cover is shown at most twice its size, so it's never blown up into a blur. Console cards show the relay contact from the app icon: closed onto the amber dot when the console is on, open in rest mode. The spec line has no more middle dots.
- **Empty states:** with no consoles, Home shows a drawing of three empty console stands. With no streams yet, Recent streams says what will appear there, next to a drawing of an empty film reel. Both are still drawings, so nothing moves.
- **Blue is the choice you made:** selected options in Settings, the main button on a page, the chips and the keyboard's Done key are blue. White is only ever where you are (focus).
- **Connecting and reconnecting:** if a connect fails, the step it stopped at turns red. While reconnecting, the screen shows the open relay contact and “Link open, game held”.
- **Stream summary** is a page on the plain background, not a card full of cards. Its tiles and chart are solid.
- **Fewer weights, no middle dots:** text uses two weights (regular and medium). The “·” separators across the app are now commas or spacing.
- **New default background:** Midnight, which stays still. Animated is still in Settings > Appearance, and if you'd already picked it, nothing changes.
- **Android TV:** everything is drawn 1.5× on every TV, and the smallest text is 24 px on a 1080p screen. The stream-logs page now fits on one screen. The stream menu uses the same colours as the PC app.
- **Control Center:** the header shows the live relay contact. Volume, Sharpness, Bitrate and Picture fill blue (they used to be white), and charts use the light blue. The latency bands use the shared green, orange and red. There are no more middle dots.
- **Performance overlay:** larger text (18 px), value pairs with space between them, and it sits inside the picture's 5% margin instead of in the corner.
- For developers: the screen test now fails if any TV text is under 24 px, and a Control Center test keeps its draw list under 480 of the 520 slots.
- Not done from the plan: the Android TV stream menu is still the standard dialog, recoloured. The left-side panel needs a test on the TV first. The Control Center dock is still narrower than the tiles.
- Untested on hardware.

## v2.13

**Night relay, part 1: one set of colours everywhere**

The first step of the full redesign. Every colour on every screen now comes from one short list, shared by the menus, the Control Center and the Android TV app.

- **Calmer backdrop:** the page is a deep, near-grey ink. The blue glow behind everything and the dark vignette at the edges are gone, so the game art and your stream numbers stand out instead.
- **One blue:** buttons and highlights use the blue of the PSRelay icon. Lighter blue is kept for chart lines and progress rings.
- **Orange means “worth a look”:** warnings (Some, Fair, OK) are orange now, not amber. Amber is kept for one thing only: the relay contact that lights up when a stream is live.
- **Easier to read:** grey text is a little brighter, and every grey has at least 6:1 contrast on the page.
- **Cards are solid,** not see-through glass, and corners are slightly tighter (10 and 16 px).
- **Backgrounds:** Aurora, Nebula and Dusk are retired, and if you'd picked one you'll now see Midnight. The Purple and Pink highlight colours are retired too, and those choices become Blue. Animated, Midnight, Ocean, Carbon and Black remain.
- **Control Center** uses the same colours: the same blue, orange warnings and ink tiles.
- For developers: the colour-literal ceiling dropped from 193 to 1, and a test now checks that the Android colours match the web ones.
- Untested on hardware.

## v2.12

**Control Center words and the last menu polish**

- **Control Center:** “Right now” and “Adjust” in sentence case. The Bitrate tile now reads “10.8 Mbps, 40 asked”, so it no longer looks like it contradicts Adjust's 30 Mbps (that one is for the next reconnect, and says so). Lost frames say “none”, “some” or “many” beside the amber, so colour isn't the only signal.
- **Software update** shows the release notes as headings and bullets instead of raw Markdown.
- **Stream summary:** a number that wasn't measured says “Not measured” instead of a bare dash, and a warning word under a number (“Some”) is small again; it had been drawn at the size of the number.
- **Stream details:** the rest of the screen is dimmed behind the sheet, so the next stream row no longer shows through under it.
- **Button mapping** says how many buttons the list has and fades its last row, so you can tell there's more below.
- **Launch screen:** its four tiles always sit in one row (the last one used to wrap alone onto a second line).
- For developers: a test now caps the number of colours written outside the style tokens at today's 193, so it can only go down.
- Not changed from the review: the Control Center dock still ends before the tiles' right edge. Widening it changes which control Down and the mouse land on, which the Control Center's own tests pin, so it needs its own pass. And the Bitrate meter's “30” label was already centred on its 30 Mbps step; the review was wrong about that one.

## v2.11

**Cross enters a settings row, as on PS5**

- **No more changing a setting by accident.** On a Settings row with more than two choices (Quality, Latency mode, Frame pacing, Bitrate, Colour …) Cross used to step to the next value, so one stray press changed it. Cross now enters the row: the choices get a white outline, Left and Right pick, Cross is Done and Circle puts the old value back. Moving Up or Down keeps what you picked.
- Left and Right still change a row without entering it, as before.
- Two-way rows (On/Off, 30/60) still flip on Cross, like a PS5 switch; the prompt bar now says “Switch” there and “Choose” on the others (it used to say “Select” while Cross changed the value).

## v2.10

**One focus, fewer tells**

- **White means focus, as on PS5.** Only the button you're on is solid white. The suggested button (Connect, Play Again) is a brighter glass until you move to it, so two things never look selected at once. The glow around a focused white button is gone.
- **Labels in sentence case.** “Your consoles”, “Recent streams”, Settings group names, the launch and summary kickers and the history's day labels no longer use spaced-out capitals.
- **Plain edges.** Add Console, the “See all your games” offer and the alternative pairing cards lose their dashed borders; dashes now only mean the PS5-aim line in the charts.
- **Notices as a small pill in the top bar.** “DualSense connected” and the like now sit between the logo and the status chips, on PC and TV, instead of covering the corner of Home, the Settings text or a pairing card.
- **Fewer toasts over what you're looking at.** Settings no longer shows “Changes are saved…” over the row above (the row's own Saved tick says it), and while pairing, “Signed in as …” is written into step 1 instead of a toast over the first console.
- **Remove is last** in Console options (Connect, Cancel, Remove), so a press to the right of Connect can't land on it.
- **Drawn icons in the connect tracker** instead of text characters that looked different per font.
- **Game tiles grow smoothly:** the focused tile scales instead of changing size, so the row no longer re-lays itself out during the animation.
- docs/ux-laws.md law 1 now says “white means focus” instead of “white primary pill” (the menu review plan, approved 13 Dec, was built without the laws checklist).

## v2.9

**Seven menu fixes that players would hit**

- **Up from the game row goes back to your console.** Up from a game used to pick whichever card was nearest on screen, often Add Console, so the hero switched to “Add a console” and Cross opened pairing. Each row now remembers where you left it: Up returns to the console you were on, Down returns to the game you left, and Up from Recent streams returns to that game too. Switching console starts its game row fresh.
- **“See all” is never hidden.** Moving down to “See all N streams” now lifts Home far enough that the button clears the prompt bar.
- **A failed connect keeps its reason.** Each connect attempt now has a number that rides on every event of that stream, so a late progress or watchdog event from an earlier attempt can't repaint the failure screen, wipe its reason, or even close it as “Streaming”.
- **Android TV: launch, reconnect and the first-run page fit the screen.** They start from the TV's safe area, the clock is a smaller ring (280 px), the title stays on one line, and the first-run answers are pinned at the bottom.
- **The stream summary keeps Play Again and Done on screen,** on PC after Square opens all the numbers and always on TV. Save Report now joins that pinned row when the numbers are open.
- **The screen test now covers these screens and three D-pad walks** at laptop and TV size.
- Not tried on a TV or a PS5 yet: the TV layouts were checked in a browser at 1920×1080 with the TV's zoom.

## v2.8

**Groundwork for the menu fixes**

- **Less work while you stream.** The old web Control Center window, which stays hidden while PSRelay's own engine streams, was still sent every stream event (stats, progress and the rest) several times a second. It now gets only the four kinds it reads: controller moves, open, reconnecting and route.
- **A screen test in CI.** A new check opens the app's demo mode at laptop and Android TV size, walks to home, the game row, console options, Settings, pairing and the first-run page with the same keys a controller sends, and fails if the focused item is off screen or under the prompt bar, or if a page's buttons fall outside the screen (on TV, outside the safe area). The TV first-run page is listed as a known failure until v2.9 fixes it; the test fails if it starts passing while still listed.
- **The demo mode matches the real settings.** Its config now has every setting the app has, with the real defaults (Auto bitrate and Frame generation rows used to show nothing selected), sample streams use the real report fields (the summary no longer prints “1080pp”), and it reports the bundled pairing helper like the real app does. A test fails if a new setting is missing from it.
- No visible change to the app itself.

## v2.7

**Two small App icon fixes**

- **A sharp window icon on scaled screens.** When you change Settings › Appearance › App icon, the new title-bar and taskbar icon now uses the size Windows asks for at your display scale (for example 24 px at 150 %), not a stretched 16 px one.
- **Draw-on isn't cut short any more.** If a launch starts again within 1.6 s (cancel, then Connect), the logo animation now plays in full instead of snapping to the finished mark partway through.
- For people working on PSRelay with Claude Code: the three community plugins in `.claude/settings.json` are now pinned to the exact versions that were reviewed, so a new upstream commit can't run here unreviewed.

## v2.6

**The README, brought up to date**

- **New screenshots of the current app**, each in the section it shows: home, Android TV, Recent streams, Stream history, the launch screen, the Control Center, the stream summary, pairing and Settings. They come from the app's demo mode with placeholder game art; the Control Center one is rendered from the engine's own layout code.
- **Everything checked against the app as it is now:** the game row and Recent streams on the home screen, the v2.2 launch, reconnect and summary screens, Latency mode, L1 and R1, the Settings categories as they're named today (Network, Controller & Sound), the v2.X download names, and stream logs as an opt-in choice (the old text still said they were required).
- **Lighter on internals.** The file tree, the diagram and the patch details are gone; building from source is a short pointer to the build scripts.
- **A Disclaimer section:** not affiliated with Sony Interactive Entertainment, trademarks, no Sony software or artwork included, your own account under Sony's terms, no warranty, use at your own risk. Credits and licences now also list Inter.
- The screenshots are JPEGs and about a quarter of the old size, so the page loads faster.
- No change to the app itself.

## v2.5

**A new icon: the relay switch**

- **New app icon.** PSRelay's icon is now the relay symbol from circuit diagrams. The coil on the left is the PS side, the switch arm on the right is the R side, and the contact lights amber when the arm closes, the moment you're connected. It's drawn as original artwork, with no console-maker logos or controller-button shapes. It's on PSRelay.exe, the window and taskbar, the Android TV launcher (square and round) and the TV banner. The README has [a short section on it](README.md#about-the-icon).
- **Settings › Appearance › App icon.** Blueprint (blue, the default), Midnight (near black with cyan lines) or Paper (white with blue lines). It changes the mark in the top bar, Settings and the launch screen at once, and on Windows the window and taskbar icon too. The PSRelay.exe file icon and the TV launcher icon stay Blueprint: Windows and Android read those from the app's files, so they can't follow a setting.
- **The whole symbol at small sizes.** At 16, 24, 32 and 48 px the full symbol is kept, with heavier lines, solid terminals and no grid, so the taskbar icon still reads as the same mark.
- **Draw-on.** The circuit draws itself, the arm snaps shut and the contact lights, in 1.4 s. It plays on the top-bar mark once when PSRelay starts and on the launch screen when a connection starts. It's a few SVG strokes shown before any stream, never during one. With Reduce motion on, in PSRelay or in your system, the finished mark shows instead.
- **Field guide checks.** WCAG 2.3.3 and the motion chapter (Draw-on is short, plays once, and is off with Reduce motion); 1.4.1 (connected is shown by the closed arm as well as the amber colour); 1.4.11 (lines are 3:1 or more on every finish); Jakob's law (a setting row like Colour and Background, in the same category); Doherty threshold (nothing waits for the animation); 10-foot UI (the launch mark is 56 px). The app icon row is a 3-way segment, like the other Appearance choices.
- **Untested on real hardware.** The icons were checked in screenshots and the tests only. The live taskbar icon swap has not been tried on Windows yet.

## v2.4

**Recent streams are back under the game row**

- **Recent streams show again.** v2.3's game row is taller than the old Connect button, so on a 1920 x 1200 screen the Recent streams tiles had slipped below the bottom edge. Now, when you go down to the game row, the screen slides up just enough to show the row, the line under it, the Recent streams heading and your last stream. The console cards slide partly off the top, the way a console's home screen moves to its next row.
- **Down from the game row goes to Recent streams.** The focused game tile is drawn bigger, so pressing Down used to jump sideways to Console home. Down now always leaves the row.
- **A PSN console's card says "Via PSN" when you're signed in.** The cards were drawn before PSRelay had checked your PSN sign-in, so the card said "Sign in to PSN" while the top bar said "Via PSN". The cards now repaint once the sign-in state is known, and the top bar says "Not signed in" when you aren't.

## v2.3

**Your games on the home screen: pick one and PSRelay takes you there**

- **The game row.** Focus a console and a row of your games sits under it, most recent first. The focused game's art fills the background, blurred, and its name, when you last played it, trophy progress and latest trophy replace the console's lines.
  - **Console home** is always the first tile. It does what Connect always did: it wakes the console and stops at its own home screen. Square on it still opens the console's options.
  - Up to 8 games show, then **All games** opens every game as a grid.
  - **Square on a game:** Play, Open Console Home Instead, Pin to the Front of the Row, Hide From This Row, Show Hidden Games and Refresh Games List. A note says PSRelay can't see which games are installed.
  - L1 and R1 switch consoles from anywhere on the row.
- **Where the games come from.** PSRelay reads your PSN account's trophy list: every game you've played, with its art and trophy progress. A test on a real account showed Sony lets PSRelay's sign-in read trophies but not the play-history list, so there's no "time played" yet. The list is account-wide and is cached, so the row shows at once. If PSN fails, the last good list stays.
  - **Not signed in:** the row lists games PSRelay saw running on that console. The console names its running game when PSRelay looks for it on your network. A tile offers PSN sign-in for the full list.
- **Play.** Remote Play has no "start this game" command, so PSRelay does what you would: once the picture is up, it presses buttons on the console's home screen, where you can see them.
  - It only presses buttons when it woke the console from rest mode itself, because then the console's home screen is in a known state.
  - **Your last-played game:** PSRelay presses Cross for you.
  - **Any other game:** PSRelay presses Right to reach it, then stops so you can press Cross yourself.
  - **The console was already on, or you're connecting through PSN:** PSRelay presses nothing and shows a note saying what to do.
  - **A game is already running:** if it's the one you picked, you're straight in. If it's a different game, PSRelay never closes it. A note says to close it first.
  - Any button on your controller hands control back at once. PSRelay never presses PS or Options. On your home network, PSRelay checks afterwards that the right game started.
  - The launch screen says "Opening <game>".
- **Android TV:** the same row and the same rules for Play (GameLibrary.kt, LaunchAssist.kt). Notes show as short messages.
- **Cost:** the background is the game's small icon drawn into a 64 × 36 canvas, then stretched by the page. There's no live full-screen blur. Art downloads only on the home screen, never while streaming, and the cache is capped at 50 MB. Uploaded logs record why PSRelay pressed a button, never the game's name.

Checked against `docs/ux-laws.md`:
- Jakob's law: a row of square tiles with the focused one bigger is the layout console players already know. PSRelay borrows only the layout, not any console's look.
- Hick's law and choice overload: 8 games, then All games. The rarer actions are behind Square.
- Doherty threshold: the cached row draws at once and refreshes behind it. Placeholders hold the row's shape the first time only.
- Visibility of system status: the launch screen and the notes say what PSRelay is pressing.
- User control and freedom: any button takes over, and a running game is never closed.
- Honest design, no dark patterns: "can't see what's installed" is said plainly, and PSN sign-in is an offer tile, not a nag.
- WCAG 2.2: the focus ring is white with a halo, not size alone (2.4.7). A dark scrim keeps text at 4.5:1 over any art (1.4.3). Each tile has a name for screen readers.
- Reduce motion: no tile or background transitions.
- 10-foot TV: the row slides up on a short screen so it and its hint stay in view, inside the TV safe area.
- Known gap: no time played. Sony's play-history list needs a sign-in PSRelay doesn't have.

## v2.2

**A new look for the Control Center, launching, reconnecting and your streams**

- **Control Center (Windows):** three rows now.
  - **Right now** has five read-only tiles: a score for the last minute (a number, with its grade under it), frame rate bars, bitrate with a dashed line where the PS5 aims, a latency meter (Great, Good, OK, Slow) that splits the network from this PC, and the frames lost in the last 30 s.
  - **Adjust** has Volume plus step meters for Sharpness, Bitrate and Picture. Bitrate and Picture say "Next reconnect" or "Reconnect to apply".
  - **The dock** keeps the same eight buttons, and each shows its state in words.
  - The tiles are painted once a second into the same single texture as before, so the stream gets no new GPU work. The tiles aren't focus stops, so the D-pad goes from the dock straight to the controls.
- **Launching:** the six steps are capsules in a row, with the current one filling. A large clock shows the elapsed time next to how long this console usually takes. Tiles show your network, picture settings, controller battery and how your last stream went.
- **Reconnecting:** the screen is now called "Holding your game". It says your game keeps running on the PS5, shows three steps, and shows a countdown ring before the next try. A chart shows the bitrate in the minute before the drop, and a line explains that Circle won't end the stream here.
- **Stream summary:** a full page. It has a minute-by-minute bitrate chart with the PS5's aim, rough patches and reconnect markers, a coloured strip with one cell per minute, and four tiles: frame rate, round trip, freezes and bitrate. Square shows the rest and Save Report.
- **Home: Recent streams.** Under Connect, your last three streams sit one under another, each a full-width tile with grade, when, how long, a small bitrate chart and the key numbers. Going down slides the home screen up, the way a console's home moves to its second row.
  - Cross on a tile opens its details, with the same chart and tiles. Left and right move between streams.
  - "See all N streams" opens **Stream history**: the last 30 days (time played, grades, round trip stream by stream, reconnects per hour), then every stream by day. L1 and R1 filter between All, Through PSN and Home network.
  - PSRelay now keeps up to 200 streams (it was 50).
- **Android TV stream menu:** three read-only tiles above Resume, Reconnect and End stream: bitrate over the last minute with the PS5's aim, round trip as a word and a four-band meter, and picture repairs in the last minute. They use the numbers the TV already reads every 5 s.

Checked against `docs/ux-laws.md`:
- Common region and proximity: each number sits in its own tile, with its label.
- Similarity: the same rings, tiles and band words on the PC, in the Control Center and on the TV.
- Hick's law: the home screen shows three recent streams, and the rest are one press away.
- Doherty threshold and labor illusion: the launch steps and the clock show progress every second.
- Peak-end rule: the summary leads with one verdict.
- Colour is never the only signal: every coloured value also has a word.
- 10-foot checks: no new text smaller than the body size.
- Reduce motion: it turns off the new transitions.

Knowingly left out: the optional stream overlay tiles, and a blurred last frame behind the reconnect screen. Neither was needed to ship this.

**Checked in a browser with the built-in mock and in the Control Center preview, not on the laptop or TV yet.**

## v2.1

**Nothing spills out of its shape any more**
- **Stream summary:** "Excellent" ran past the edge of the grade ring. The ring is a little larger and the grade uses the body text size, so every grade (Excellent, Good, Fair, Poor) sits inside it, on the PC and the TV.
- **"✓ Saved" no longer sits on the choices.** It was drawn in the row's top-right corner, over the edge of the segmented control (Picture fit's Stretch). It now appears beside the setting's name, where nothing else is drawn.
- **PlayStation account row (signed in):** the "Signed in as" pill wrapped onto two lines and the help line was cut off mid-sentence on the TV. The pill stays on one line, and the unfocused help is a short whole sentence (the full one shows on focus).
- Every other screen was swept with an automatic check for text that leaves its box or overlaps other text (home, Settings on every page, dialogs, pairing, connecting, reconnecting, stream summary with each grade, phone sign-in), on a 1280 x 800 window and the TV layout. It found nothing else. The in-stream Control Center was checked in its preview at 1280 x 800 and 1920 x 1080.

Checked against `docs/ux-laws.md`: aesthetic-usability, feedback loops (the Saved tick is still where the change was made, now readable), proximity (the tick beside the setting it confirms), the type and layout chapter checks (text fits its container, no truncation mid-sentence), and the 10-foot check on the TV layout. Nothing knowingly broken.

**Checked in a browser with the built-in mock, not on the laptop or TV yet.**

## v2.0

**Faster PSN connects when a STUN server is down**
- To open a connection through PSN, PSRelay asks a public STUN server what its internet address is. libchiaki asked the servers on its list one after another and waited 5 s for each. On 9 Dec the first server on the list never answered, on all 4 tries, so each connect lost about 4.5 s, twice (once for the control connection, once for the data connection).
- Now PSRelay asks every server on the list at the same moment, from a separate socket, asks again every 0.5 s any that haven't answered (so one lost packet doesn't cost a working server), and puts them in the order they answered. Servers that haven't answered within 1.5 s are skipped. If none answers, the list stays as it was and works the old way. Windows and Android TV both get this.
- Logged as `PSRelay STUN: N of M servers answered in X ms, fastest ...` and `PSRelay STUN: skipping ... (no answer)`.

**Android TV logs show decode time**
- Every 5 s the TV log adds `PSRelay decode: X ms average (worst Y ms), frame complete to picture Z ms`. This is the TV's version of the Windows LATENCY line, so TV lag can be compared with the PC's.

No change to the picture, the stream's bitrate or how frames are decoded and shown.

**Not tried on real hardware.** The STUN change was tested against fake STUN servers in CI.

## v1.99

**Menu fixes from a full pass through every screen (Windows and Android TV)**
Every menu, dialog and flow was opened in turn on a 1280 x 800 window and a 1080p TV layout, looking for anything drawn wrong or happening in the wrong order:
- **Dialogs now dim what's behind them.** The dim layer behind a dialog had no style at all, so Console Options, confirmations and the stream summary floated over a full-bright home screen, and a click beside a dialog did nothing (it now closes it, like Circle).
- **Settings rows with longer help no longer touch their edges.** A focused row that opens its help to several lines (Wi-Fi mode, Diagnostics report, DualSense features) had no padding above and below, so the text ran into the focus ring. Focus also no longer gets cut off at the top or bottom of a scrolled Settings page or the Button mapping list.
- **The home screen fits.** The "In rest mode: PSRelay wakes it" note took a line of its own, which pushed the Options hint off the bottom of the TV screen; it now sits with the other notes. The last stream's grade sits on the hint's row instead of under it, where it was cut off on a 1280 x 800 window and on the TV (only a thin line showed).
- **Button hints say what Cross does.** Rows that open something (Button mapping, PlayStation account, Diagnostics report) showed "D-pad Change", which did nothing there; they now show "Open". The Add Console button under the Add card showed "Connect".
- **Pairing: Circle leaves once you're signed in.** After signing in to PSN, Circle on "Choose your PS5" went back to the sign-in step, which jumped straight forward again and searched again, so there was no way out with the controller.
- **Android TV: no empty Controller page.** Every row there is a PC one, so the TV's Controller category was a page with nothing to select. Its stream-menu hint is on the home screen already.
- **"Start with the mic" shows only with the Microphone on.**
- **The update note doesn't cover the update dialog.** "PSRelay v1.x is available, open Settings → System" popped up over the Software update dialog's Install button; it isn't shown while Settings or that dialog is open. Controller notices also wait until a dialog closes.
- **Connecting:** a failed connect no longer shows the Control Center tip, and the reconnect screen keeps saying why the stream dropped while it connects again (it fell back to "The stream dropped").
- Smaller: the Colour row's short help is a whole sentence, and "Finish signing in on Sony's page" has room under its buttons.

Checked against `docs/ux-laws.md`: aesthetic-usability, common region and figure-ground (the dim layer), recognition over recall and similarity (prompts that match the row), feedback, no dead ends and user control (pairing Back, the TV Controller page), progressive disclosure (mic row), Von Restorff (nothing over dialogs), and the 10-foot and layout chapter checks (nothing clipped on a TV or a 1280 x 800 window, focus never cut off, 4 px spacing steps). Nothing knowingly broken. The last stream line ellipsises its console name on a 1024-wide window rather than wrapping off screen.

**Checked in a browser with the built-in mock (Windows and TV layouts), not on a real PC, TV or PS5.**

## v1.98

**Neutral wording in the app and its notes**
- Settings help, notices and stream tips no longer compare PSRelay with other Remote Play apps by name, and neither do the README, this changelog or the code's comments. Nothing else changes: same settings, same defaults, same behaviour.
- Checked against `docs/ux-laws.md`: only wording changed, so the laws that apply are about text. Clarity and plain language (help reads on its own, without needing another app to make sense: "1080p is the most a PS5 streams, to any app"), Jakob (the familiar names Quality, Latency mode and Frame generation stay), and the help stays within its length. No layout, focus or motion changes.
- A test (`tests/test_no_app_names.py`) keeps other apps' names out of the repo.

## v1.97

**Android TV logs show how long things take**
- The first TV stream log to reach us (v1.96, 35 minutes, clean) had no times in its session log, so the connect time and when a hiccup happened couldn't be read from it. Each session log line now starts with the seconds since the stream screen opened, like the Windows engine log (`[I +12.34] ...`).
- The uploaded summary now has `connect_s` (stream screen opened to stream connected), and the TV log says `Connected after X s`.
- No change to streaming or to the screens.

**Not tried on real hardware.**

## v1.96

**Stream logs upload again**
- The logs upload token was renewed on GitHub, so the one inside v1.87 to v1.95 no longer works (GitHub answered 401, and before the renewal 404). This build carries the new token. Logs waiting in the queue on the PC and the TV are sent at the first start after updating.
- The log now says why GitHub refused the token: 401 means the token was renewed or expired (a new build is needed), 404 means it can't see the logs repository (its repository access on GitHub).

## v1.95

**Latency modes: Lowest lag, Balanced or Smoothest in one choice (Windows)**
PSRelay had four separate rows for the same trade. **Settings → Streaming → Latency mode** now sets them together:
- **Lowest lag:** each frame the moment it's ready (about 20 ms sooner, fast motion can tear), no pacing buffer. For shooters and fighting games.
- **Balanced** (the defaults, so nothing changes after updating): no tearing, adaptive frame pacing, glitches hidden.
- **Smoothest:** frame generation (v1.94: 30 fps moves like 60) and Strong recovery, for slower games. About 17 ms more lag at 30 fps.
- Each knob stays a row of its own under **Picture tuning** (Lowest lag moved there from the first page, so each setting has one row). A mix that matches no mode shows as **Custom**, and trying a mode keeps it: Custom brings it back.

Checked against `docs/ux-laws.md`: Hick and choice overload (one choice of three in front, the knobs one step away), Tesler, Jakob (named latency modes are familiar from other streaming apps), Occam (one row per setting: Lowest lag is no longer on two pages), error prevention and recovery (Custom kept), default effect (Balanced = today's defaults), cognitive load (each mode's one-line summary says its cost), information scent (Picture tuning's summary now mentions lag). Segmented control: 3 choices, 4 with Custom.

**Not tried on real hardware.**

## v1.94

**Frame generation: 30 fps that moves like 60 (Windows, off by default)**
PSRelay now blends in-between frames, built on libplacebo's frame mixer.
- **Settings → Streaming → Picture tuning → Frame generation.** On shows a blended picture between each two of the PS5's frames, so a 30 fps stream shows 60 pictures a second on a 60 Hz screen (and 60 fps shows 120 on a 120 Hz one).
- **The cost, said where you choose it:** the blend needs the next frame, so each frame is shown half a frame later (about 17 ms at 30 fps, 8 ms at 60), and fast motion can look a little doubled. That's why it's off by default.
- Each frame is upscaled (FSR and the rest) once and kept, so the in-between costs only a blend. If the graphics chip still can't keep up, frame generation turns itself off for that stream first, before upscaling steps down, and says so.
- It works only when the screen refreshes at least twice the frame rate (checked at the start and every 5 s, so moving the window to another screen counts). After a held or lost frame, or under the Control Center, nothing is blended: there's no motion between the two pictures to fill in.
- The log says whether it's on and why not ("frame generation: off (screen too slow) (screen 60 Hz, stream 60 fps)"); STATS lines count the in-between pictures (`generated=`), and the stream summary records the setting.
- Not on Android TV yet: the TV's hardware decoder draws straight to the screen, with no step where a blend could go.

Checked against `docs/ux-laws.md`: Kano and default effect (a delighter on a solid core, off by default), Jakob (a familiar name for it), Tesler (the screen check and the slow-chip fallback are PSRelay's job), progressive disclosure (under Picture tuning, not the first page), similarity (Off then On), cognitive load (one short line unfocused, the cost when focused), dark patterns (the lag is stated, not hidden), flow (the only notice is the slow-chip one, as for upscaling).

**Not tried on real hardware.** Checked in CI on software Vulkan (lavapipe): the in-between of a black and a white frame is grey, and the picture is still right with FSR.

## v1.93

**Stream logs that answer "what happened?"**
Past investigations kept hitting gaps: on 9 Dec a PS5 put in rest mode was read as a one-way network blackout, the picture fit was back to Stretch with nothing saying why, and the overlay's Mbps looked like a bitrate cut. The logs now carry the evidence.
- **Who ended every engine run, and how the link looked then.** A new `END` line before each `QUIT`: `by` (user, app with its reason, engine, ps5, link or libchiaki), how many resends were waiting for the PS5's ack and when it last acked, when video last arrived and a picture was last shown, the round trip and the run's length. A "Server shutting down" while the PS5 was still acknowledging everything is the PS5's own doing (rest mode, off); the summary now says so.
- **Uplink stalls are logged as they happen**: "nothing sent from here acknowledged for X s; its frames still arrive (one-way)" and "acknowledges again after X s". The silence ride-out line includes the uplink state too.
- **STATS lines carry each interval's worst moments**: `decode_max_ms`, `draw_max_ms`, `shown_gap_max_ms` (longest wait between two pictures), `rx_gap_max_ms`, `uplink_quiet_max_ms`, `uplink_resends_max`, and `asked_kbps` next to the PS5's `ps_target` and the arrived `mbps`. The summary has a `worst` block (with stutter intervals), `asked_mbps` and `uplink_stalls`.
- **Settings changes are logged with their source**: "Settings changed (save_settings): stream.fit fit -> stretch", including migrations on load and Control Center changes. Names, addresses, keys and device names show only "(set)".
- **What you did in the menus**: one "UI: ..." line per action (Connect, Disconnect, Reconnect, settings saved, route changed ...), with only plain choices, never names, addresses or PINs. Disconnects say which button (stream menu, Control Center End stream, cancelled while connecting, reconnecting screen, PSRelay closed), and PSRelay's QUIT to the engine carries that reason.
- **The summary** has all picture and latency settings (fit, upscaling, present, pacing, recovery, HDR, ...), the network type (cable, Wi-Fi with band and signal, VPN) and link speed, who stopped the stream and who ended each run.
- **Android TV in parity**: its stats line adds the PS5's target and the uplink state, a `PSRelay END` line says who ended the session, "Stream ended: ..." says what ended it, UI actions and settings changes are logged the same way, and the uploaded summary has who ended it and the stream settings.
- The consent page now also lists the settings you changed, the menu buttons you pressed and the network type.

Checked against `docs/ux-laws.md`: only the consent page's text changed (it lists what's sent, so it stays honest: dark patterns, transparency); no layout or flow change. **Not tried on real hardware.**

## v1.92

**The full UX field guide: readable on a TV, clear without colour, and stream logs as a real choice**
PSRelay checked against all 46 laws and the chapters of the UI, UX and motion field guide (plan: https://claude.ai/artifact/PQJqEtxcRTvZjZNckptQmt), on top of v1.88's 20 laws.
- **Stream logs are your choice** (your pick on 9 Dec). The first page asks "Share anonymous stream logs?" with **Share Stream Logs** and **Don't Share**, which look the same; PSRelay works either way. **Settings → System → Share stream logs** changes it later; turning it off deletes logs still waiting to be sent. Players who agreed before keep sharing.
- **Control Center: every toggle says its state in words** under its name (Overlay Top, Wi-Fi mode On, Recovery On, Full screen Off, Mic Muted), and "on" is one colour, blue (Wi-Fi mode and Mic were green). Labels are bigger (at least 15 px on a 1080p screen).
- **Stream summary:** an amber or red number also says so ("A little low", "Some") with a mark. A suggested fix confirms on the button itself. Save Report moved behind Square with the other numbers, so three buttons remain.
- **Quality presets keep your Custom mix.** Try Balanced, High or Best; Custom stays in the list and brings your own settings back.
- **Settings:** segmented choices sit in a visible track, so the options not picked read as options. Unfocused rows show one complete short sentence instead of a line cut off with dots; the focused row shows all of it. Network's "Advanced" is now **Timeouts and MTU**.
- **Confirmations appear next to what you pressed**, not in the top-right corner.
- **Connecting says how long it usually takes** ("0:03 · usually about 6 s"), from that console's recent connects (Windows; the TV shows the timer as before).
- **Android TV:** the whole interface is 1.4× (was 1.2×) and sits inside the TV's safe area, so the logo, clock and button prompts are no longer cropped on TVs that cut their edges.
- **Screen readers:** the focused item now has a role, a name and its value for Narrator and TalkBack, and notices are announced.
- **Appearance → Reduce motion**, for TVs and PCs whose system setting isn't reachable. Cross gives a short visible press on whatever it selects.
- **First launch:** the home-network question is a full page and step 2 of setup, not a pop-up over the home screen. Step trackers are joined by a line.
- Six text sizes (was 21), nothing under 13 px; spacing in steps of 4 px; the Control Center uses the same colour values as the rest of the app.
- `docs/ux-laws.md` now lists all 46 laws and the chapter checks, CLAUDE.md's rule covers the whole guide, and `tests/test_ux_guide.py` checks what a machine can.

Checked against `docs/ux-laws.md`: colour alone (WCAG 1.4.1), control contrast (1.4.11), screen readers (4.1.2), reduce motion (2.3.3), TV safe area and text size, type scale, spacing, dark patterns (forced action, interface interference), change blindness, cognitive load, signifiers, information scent, error recovery, perceived waiting time, uniform connectedness, modals sparingly, similarity, Hick and feedback loops. Kept on purpose: the names "Recovery" and "Wi-Fi mode" (v1.59 made them one vocabulary; mere exposure), now explained by their state words and short help.

**Not tried on real hardware.** The TV layout was checked only in a 1920×1080 browser render, and screen-reader support wasn't tried with Narrator or TalkBack yet.

## v1.91

**2K as 1080p from the PS5, upscaled on your PC**
On 9 Dec the PS5 refused a 1440p stream ("Nagare did not init! AvCap failed to initialize video: [InitResult:-6]") and the fall back to 1080p cost 38 s. A PS5 streams at most 1080p over Remote Play: another chiaki-based client gets the same refusal for 1440p and 4K, and chiaki-ng has no setting above 1080p. A 2K or 4K picture from a PS5 is always the PS5's 1080p upscaled, not a 1440p stream.
- **Stream resolution 1440p now means 1080p from the PS5, upscaled to 2K** with FSR on this PC, the same as the Control Center's "2K upscaled". A saved 1440p setting switches by itself. No refused connect, no 38 s wait, no note.
- Stream resolution offers 720p and 1080p; 2K is under **Upscale to**.
- **4K is gone** (your choice), from Settings and the Control Center on Windows and from the TV's Upscale to. A saved 4K (asked of the PS5 or upscaled) becomes 2K.
- The v1.90 memory of a refused resolution is no longer used: the PS5 is never asked for more than 1080p.
- On a screen smaller than 2K (such as a 1920×1200 laptop), Upscale to 2K builds the picture at the screen's size, the most it can show (as before).

Checked against `docs/ux-laws.md`: Tesler (PSRelay absorbs the PS5's limit instead of the user), Postel (old 1440p/4K settings are accepted and converted), Hick (fewer choices: two that could only fail, and 4K), Jakob (2K/4K mean what they mean in other Remote Play apps), Doherty (no 38 s failed connect).

**Not tried on real hardware.**

## v1.90

From the 9 Dec stream on v1.89 (Windows).
- **A resolution the PS5 refuses is remembered on the home network too.** With 1440p asked, the PS5 quit before any video ("AvCap failed to initialize video") and the switch to 1080p cost 38 s. PSRelay already remembered this through PSN; now it remembers it per console on the home network as well, and the next stream starts at 1080p with a note. Picking 1440p again in the Control Center and pressing Reconnect tries it once more.
- **"Streaming" means a picture arrived.** With PSRelay's own engine, the stream counts as started only once the first frame is decoded, at home as through PSN. Before, the handshake's traffic at home already read as "Streaming", even when the PS5 then refused the video.
- Picture fit: nothing in v1.85 to v1.89 changes it (the one-time switch from Stretch to Fit was in v1.84). Stretch can only come from the Picture fit row in Settings, so it stays as chosen.

**Not tried on real hardware.**

## v1.89

**Sign in on the TV with your phone, and connect when PSRelay starts**
The last part of the UX plan (phase 4). Checked against `docs/ux-laws.md`: Postel, Tesler, Fitts, goal-gradient, Doherty, feedback loops and Jakob.
- **Android TV: sign in to PSN with your phone.** Sign-in now shows a QR code, like Sony's own TV app. Scan it, tap Sign In with PlayStation on the page that opens, sign in on Sony's page (passkeys and saved passwords work there), then copy the address Sony ends on and paste it back into the same page. The TV finishes by itself and the steps tick off on screen. Sony sends the sign-in only to its own page, so this paste is the one step Sony's app doesn't have. The page exists only on your home network, at a random address, while the sign-in screen is open (15 minutes at most); nothing goes through any other server. Pasting just the code works too. **Sign In on This TV Instead** opens the old page with the TV keyboard. Not yet tried on a TV.
- **When PSRelay starts: Connect** (Settings → Consoles & Pairing, off by default). PSRelay counts down 5 seconds ("Connecting to Living Room PS5"), then connects to the console you played last and wakes it from rest mode on your home network, the same as pressing Connect. Circle or **Stay on Home** stops it. It never starts before the first-launch pages or while an update is waiting. Whether a PS5 in rest mode wakes through PSN (away from home) isn't tested yet.
- Settings keeps the focus on the PlayStation account row when a sign-in finishes.

**The stats overlay shows what the PS5 allows next to what arrives (Windows)**
From the 8 Dec stream (23:20 to 23:55, through PSN). The stats overlay showed 1.6 to 1.9 Mbps, which looked like the bitrate dropping to 2 Mbps.
- The overlay's Mbps is the video that arrived in the last second. In a menu or a still scene the PS5 sends very little, because the picture is already sharp. On 8 Dec, 55 of the 63 readings under 2.5 Mbps were at a full 30 fps with no loss, while the PS5 was allowed 20 to 39 Mbps. The other 8 came during network outages.
- The overlay now reads, for example, "1.8 of 38.8 Mbps": what arrived, then the PS5's own target. When the PS5 really lowers its bitrate (after an outage it stayed at 20 to 22 Mbps for minutes, and once fell to 12.4), the second number shows it. The Control Center already showed "PS5 aiming for N of M Mbps"; the overlay now matches. Not tried on real hardware.

## v1.88

**Menus checked against 20 UX laws (Windows and Android TV)**
From a review of every screen against the laws in `docs/ux-laws.md` (Hick's, Miller's, Fitts's, progressive disclosure, peak-end and the rest). Every menu and feature from now on is checked against the same list (CLAUDE.md). Nothing here runs while a stream plays.
- **Settings → Streaming starts with Quality**: Balanced, High or Best. Each sets resolution, the bitrate ceiling (25, 40 or 50 Mbps, auto bitrate on) and upscaling. Frame rate, codec, Picture fit and Lowest lag stay rows of their own and no preset changes them. Settings that match no preset show as **Custom**, so nothing changes after updating.
- Everything else moved one step down, under **Picture tuning**: resolution, bitrate, auto bitrate, upscaling, FSR, colour, recovery, overlay, pacing, priority and the latency test. The page went from 19 rows to 8.
- Help text is one line until its row has focus, then shows in full.
- **Controller & Sound** (was Controls) now holds Volume, Microphone, DualSense features and Motion controls, which were under Streaming.
- **Network**: connection timeouts, reconnect attempts and MTU are under **Advanced**. "Look for consoles on this network" moved to Consoles & Pairing. On Android TV the empty Network category is gone.
- One Stream resolution row instead of two (the old "Ask the PS5 for" row did the same). Every switch lists Off before On. "Update access" shows only when a token is saved or an update check failed; the chiaki-ng path only when the built-in copy is missing.
- Drawn icons in Settings and pairing, in place of text characters.
- **Home screen**: the console's status comes first, then the Quality preset and the numbers (the IP address is in Console Options). A line under Connect says how to open the Control Center during a stream, and a **Last stream** line shows the last session's grade.
- Controller notifications wait while a full page is up (first launch, pairing, connecting).
- **Pairing** shows the steps of the path you're on: Sign in, Find, Done for a console added from your PSN account; the link-code steps appear only when you use a code. "Skip" is now "Use a Link Code Instead".
- **First launch**: the stream logs page is step 1 of 3 (Stream logs, Add your PS5, Play), with the same facts in three boxes. Agreeing goes straight to pairing when no console is added yet.
- **Stream summary** leads with a grade ring and the verdict in words ("1 h 17 min of smooth play"), then four numbers. Bitrate, packet loss, reconnects and PC latency open with Square. Buttons: Play Again, Done, Save Report, with focus on Done so a stray Cross never starts a stream.
- **Control Center** (Windows): after changing Bitrate or Picture, the Reconnect button turns blue and reads "Apply now".
- **Android TV stream menu**: Resume, Reconnect and End stream with round icons and a line each, in the Control Center's dark look. Same list underneath, so the remote and controller work as before. Not yet tried on the TV.
- **Settings**: L2 and R2 jump to the top or bottom of the page you're on (shown in the prompts, with the right names for Xbox and Switch pads). A changed setting shows "✓ Saved" for a moment.
- **Check this PC** lists what it's testing and counts the seconds, in place of a bar that only looked like progress.
- **Menu sounds** (Settings → Appearance, Off by default): a soft click when you move, choose or go back in menus. Never during a stream.

## v1.87

**Stream logs go to GitHub by themselves (Windows and Android TV)**
- New first page, shown once on the first launch of v1.87 (existing installs too, since this is the first version that shares logs): what's sent, what's removed, when and where. **Agree and Continue** saves the answer and it's never asked again. **Don't Agree** (or Circle) explains that PSRelay can't be used without it and offers **Quit PSRelay**; there's no way past the page otherwise. Connecting is refused without the agreement as well. Controller-navigable like the rest of the app.
- After every stream, PSRelay bundles what that stream wrote into one file: how it ended (the summary, without the console's name), and the new lines in PSRelay's log, the engine's log and chiaki-ng's log. On Android TV that's the session log and the app's own log lines.
- The logs are anonymous. Before anything leaves the device: console keys, PSN tokens, PSN account IDs and names, emails and long hex/base64 strings are removed (the diagnostics report's rules), and so are console names, the PC's name, the Windows user name (in paths too), MAC addresses and IP addresses. An IP is replaced by what kind it was (`[lan-ip]`, `[cgnat-ip]`, `[public-ip]`, `[ipv6]`), which is what matters for studying a connection; 0.0.0.0 and loopback stay, since they show bugs. Each PC or TV is known only by a random 8-character ID.
- The queue is sent to the private PsRelay-logs repository, one file per stream: `<device id>/<date>/<time>-<windows|androidtv>-v<version>.txt`. Files over 256 KB are gzipped.
- Nothing is sent while a stream runs. Sending waits for the stream to end and goes through GitHub's other servers when the usual one doesn't answer, like the updater. A failed send stays queued and is tried again after 1 minute, doubling up to 30 minutes, and at every start. The queue keeps at most 60 files (150 MB), oldest dropped first.
- Release builds carry a token that can only read and write the logs repository (the LOGS_UPLOAD_TOKEN secret). Builds without it keep the logs queued.

## v1.86

From the failed connects on 7 Dec, 20:00 to 20:15: the internet line on the PC's side was losing 6-11% of its packets, to anywhere. Windows and Android TV both.

**PSRelay tells you when your own internet is losing packets**
- Before a reconnect, PSRelay sends 50 tiny DNS queries over 5 s to two public servers (1.1.1.1 and 8.8.8.8) and counts the answers. Plain UDP, like the stream: no admin rights needed.
- If 5% or more go unanswered, it says "Your internet connection is losing packets (N% lost on the way to the internet, not just to your PS5)" and waits before trying again: 15 s, then 30 s, then 60 s, checking again just before each try. When the line is clean again, it reconnects.
- Before, it reconnected 5 times in about 4 minutes into the bad line. Every try failed, and nothing said the PS5 wasn't the problem.
- The first reconnect after a drop still goes at once; the check's answer is waited for from the second one on. Retry now skips the check. A server that answers nothing at all (blocked on that network) is left out, and when neither answers, reconnecting goes ahead as before.
- These waits don't use up the reconnect allowance.

**"Unknown" has a reason now**
- When the PS5 never confirmed the start of the stream (its reply got lost), libchiaki quit without a reason and PSRelay showed "Unknown". Now it says "The connection failed while the stream was starting", with a tip about a lossy internet connection. Android TV shows the same text.

**Recovery: Strong holds the picture as briefly as On**
- On Strong, the last good picture was still kept up to 250 ms after a loss (v1.84 only shortened On). 7 Dec on Strong: 38 lost packets froze 255 frames, about 8 s in 2.5 minutes. Strong now holds about 3 frames (100 ms) too, and still tells the PS5 more of the loss.

**No auto refresh on a lossy internet line**
- The auto refresh reconnects to win back a bitrate the PS5 kept low. On 7 Dec at 21:24 it did that on a line losing packets, and the picture was gone for 36 s. It now runs the same internet check first; while the line is losing packets it doesn't refresh, and it watches a full window again before the next try.

**SDR when the screen isn't showing HDR**
- With HDR asked for (HEVC HDR) and Windows HDR off on the stream's screen, the PS5 sent HDR10 and PSRelay tone mapped it, which looked duller than an SDR picture. The engine now asks the PS5 for SDR in that case, and HDR again whenever the screen has HDR on. On Android TV, HDR is asked for only when the TV supports HDR10.

**Not tried on real hardware.** The internet check runs against a local test server in CI; the rest is checked by the replay and unit tests.

## v1.85

A correction to v1.83, found while checking what libchiaki really hands PSRelay's loss filter. Windows and Android TV both (shared libchiaki patch).

**v1.83's capped-line rule now works on a real PS5**
- libchiaki caps the loss it tells the PS5 at 5% (12% with Recovery on Strong), and it does that before PSRelay's filter sees the numbers. v1.83's rule needed 10% or more in every report, so on a real PS5 it could never fire. The replay fed the filter the uncapped loss, which is why CI passed.
- The filter now also gets the loss libchiaki measured before its cap, and the bottleneck rule reads that. The upper bound is now 85% (it was 67%), because an 8 Mbps line under a 13 Mbps stream loses 50-70%.
- Everything else still reads the capped loss, exactly as before, so nothing else changes on a real PS5.
- The replay now caps the loss the same way libchiaki does, so it matches the real client. Two scenarios moved because of that: the bitrate held in long congestion is higher (17.7 vs 13.6 Mbps at the lowest), because the "15% or more" rule at half the bitrate was never reachable on a real PS5 either.

**Tried and dropped: an early warning from the round trip**
- The idea was to tell the PS5 about loss straight away once the round trip has grown by half (a router queue filling up), instead of waiting a second for it to last.
- In the impairment matrix it made things worse. Route changes that lift the round trip for a few seconds (no congestion) cut the bitrate 2 to 4 times, and the 8 Mbps cap lost more frames and reconnected twice. So it isn't shipped. Under a cap, the slow recovery comes from keyframes too big for the router's queue, not from when loss is told.

**Not tried on real hardware.**

## v1.84

From the 7 Dec stream (19:28 to 19:55, through PSN, next to another Remote Play app on the same line). Picture quality first. Windows and Android TV both.

**A sharper picture: more bitrate**
- PSRelay asked the PS5 for 20 Mbps and got 15-16. Another app asked for 40 and got 39-40 on the same line. That is most of the softer, blockier look.
- Auto bitrate had learned 20: since v1.69, frames FEC couldn't repair stepped the rate down after each stream, and only 10 minutes with almost none stepped it back up. On a line that loses packets on its own, at any rate, it only ever went down.
- Now those frames no longer lower the rate (the PS5 already lowers its own rate inside the asked one when PSRelay reports loss, and the floor keeps that from collapsing). A stream without a drop climbs one step (5 Mbps) for every 2 minutes played, so one 10-minute stream gets back to the top. A drop after loss built up still steps down at once, as before.
- The Bitrate setting's default is 40 Mbps (was 30). Once, on update: 30 becomes 40 (30 was the old default), and the learned rates start over from the setting. A rate you picked yourself is kept.

**A sharper picture: 1:1 on a slightly larger screen**
- On a 1920x1200 laptop, Picture fit: Stretch drew 1080p 11% taller. That resamples every pixel, so the picture was softer and drawing went from 8 to 18 ms on the Radeon 820M.
- Fit now shows the picture pixel for pixel, centred with a thin black border, whenever the screen is less than 1.25x larger than the picture (16:10 laptops, 2048x1152). FSR sharpening still applies; its upscaling doesn't run. 2K and 4K screens are still upscaled.
- Once, on update: Stretch becomes Fit. Stretch can still be picked again in Settings.

**Fewer freezes after a lost packet**
- 181 lost packets froze 765 frames (about 25 s) on the last good picture, and only 3 keyframes were asked for. Showing the damaged frames instead looks better.
- Recovery (On) now keeps the last good picture for about 3 frames (100 ms, was 250), then shows the frames as they come until a clean one. Strong keeps it 250 ms (was 500).
- A keyframe is asked for once damage outlasts the round trip + 150 ms, or 700 ms while packets are still being lost (was 1 s). Retries stay 2.5 s, then 3 s apart.
- In the replay, frozen time halves (Wi-Fi bursts: 9.0 to 4.3 s in 3 minutes; the 14:17 spiral: 7.1 to 3.2 s) and time to a clean picture drops (Wi-Fi bursts p95 970 to 790 ms). Short smears now show instead of freezing. With a PS5 that ignores corrupt-frame reports, damaged time grows (33 to 42 s); asking with no wait doubled it there, so the mid-loss wait is 700 ms, not 0.

**Not tried on real hardware.** Bitrate, recovery and the 1:1 picture are checked in CI (replay, impairment matrix, a compiled test of the 1:1 rule), not yet on a PS5 stream.

## v1.83

A new CI check plays the stream through a matrix of bad networks, and it found one real gap: a bandwidth cap below the bitrate floor. Windows and Android TV both (the change is in the shared libchiaki patch).

**The bitrate can follow a line that carries less than the floor**
- Since v1.70 PSRelay stops telling the PS5 about loss once another cut would take it below 30% of the asked bitrate (12 Mbps at 40), so Wi-Fi bursts can't walk it down to 2 Mbps.
- If the line itself carries less than that (another device starts a download, a slow hotel or 4G link), the floor kept the PS5 above it. Every frame failed until the freeze check reconnected. In the replay, with a 10 Mbps cap under a 38.8 Mbps stream, that was two reconnects and 7,600 to 10,800 lost frames in 4 minutes.
- Now loss of 10% to 67% in every report for 5 s is told to the PS5 even at the floor. In the same replay: one reconnect, about 4,600 lost frames, and the stream settles at 6.5 Mbps with almost no loss after.
- Wi-Fi bursts (clean reports in between), loss that FEC repairs (under 10%) and cliffs or blackouts (over two thirds lost) still stop at the floor. Every earlier replay scenario gives the same numbers as v1.81.

**New check: network-impairment matrix**
- The burst-loss replay now also models random loss (1 to 5%), jitter, round trip spikes to 250-450 ms, and a router queue that caps the line from a minute in, with the app's Auto bitrate on the reconnect.
- Each of its 11 rows has limits (reconnects, recovery time, frames lost, bitrate floor). CI fails a pull request or a release that makes any of them worse. The table is on each CI run's summary page.
- What it shows but doesn't fix yet: under a cap, keyframes (about 5 normal frames) overflow a small router queue and get lost, so the picture can take 30 to 75 s to come back. Watching the round trip grow as the queue fills (the roadmap's "delay-based early warning") is the next step for that.

**Not tried on real hardware.** The link, the PS5's bitrate control and its keyframe size are models.

## v1.82

From the laptop's engine logs, 29 Nov to 7 Dec (about 130 PSN connects). Windows and Android TV both.

**A PS5 that isn't answering is asked again sooner**
- When the PS5 answered a PSN connect, it joined the session within 18 s (two exceptions, at 32 and 40 s). When it didn't join, PSRelay sat out the full 50 s, four times on 6 and 7 Dec, and the next try, with a fresh session, worked every time.
- Now the PS5 gets 20 s to join. If it doesn't, PSRelay says so and asks again with a fresh session, which gets the full 50 s in case the PS5 is waking from rest mode. Once the PS5 has joined, its connection data still gets the full wait, as before.
- So a PS5 that isn't answering is asked again after about 20 s of waiting instead of 50 s.

**Hole punch waits are 30 s**
- Once the PS5 has answered, the hole punch's waits for its messages are back to 30 s (libchiaki's own value) from 50 s. On 7 Dec at 02:30 the PS5's last message never came and the try waited 52 s before giving up. 30 s still rides out the remote link's one-way blackouts (10 to 20 s).

**The connection test before the stream is shorter**
- It sends 6 pings instead of 10, each waiting up to 600 ms instead of 1 s. On 6 and 7 Dec the pings took 1.1 to 2.4 s of each 2 to 4 s test, with every answer back within about 205 ms. This saves about a second on every connect and reconnect.

**Not tried on real hardware.** The new waits were checked against the logged connects, and the patched libchiaki compiles and passes its tests.

## v1.81

From the 7 Dec logs (v1.75, v1.76 and the first v1.80 stream, all through PSN). Windows and Android TV both.

**The auto refresh no longer interrupts a bitrate that's coming back**
- After a minute of heavy loss the PS5 cuts its bitrate, here from 19.4 to 8.4 Mbps (20 asked) at 14:59. It then climbed back by itself, about 1 Mbps a minute, and was at full rate 10 minutes later. The 55-minute v1.80 stream had no reconnects.
- At 14:42 (v1.76) the same climb was under way, 10.1 to 12.2 of 25 Mbps in under 2 minutes, when the auto refresh reconnected to restore the bitrate. Through PSN that fresh connect failed three times in a row (the PS5 didn't answer, then a freeze, then a session request error), and about 4 minutes of play were lost.
- The auto refresh now waits while the PS5's target is rising by 2.5% of the asked bitrate or more per minute. A target that is really stuck (4 Dec: 7.5 of 40 Mbps, only small wobbles for 5 minutes) is still refreshed, and so is a climb that stalls while the bitrate is still low.
- The 14:36 stream's own STATS are now a test case on both Windows and Android TV.

**Not tried on real hardware.** The rule was checked against the logged STATS of the 14:36 and 14:48 streams.

## v1.80

From a read-through of the Android TV app against the Windows app, looking for places where the TV quietly behaved differently. Android TV only.

**The TV tells the PS5 about packet loss**
- The TV left libchiaki's loss cap at 0, and libchiaki never reports more loss than that cap. So the TV never told the PS5 about any loss, and the PS5 never lowered its bitrate when the network was congested. Windows reports up to 5% (12% with Recovery on Strong).
- The TV now uses the same caps and the same loss filter as Windows (v1.70's hard floor and v1.71's lasting-loss rule).
- The auto refresh's check for a clean network now sees real loss reports. Before, it always saw a clean network.

**A failed first connect is tried again**
- On Windows, a connect that fails before the picture appears is tried again: through PSN 5 more times, 4, 8 and then 12 s apart. The TV gave up after the first failure, and on 7 Dec about 60% of PSN connects failed.
- The TV now retries the same way, on the reconnecting screen with Retry Now and End Stream. When the retries run out, the connecting screen says why.
- The count of failed reconnects no longer carries over into the next stream.

**A frozen picture reconnects**
- The TV only asked for keyframes when the picture froze. If they didn't bring it back, it stayed frozen until you ended the stream.
- It now uses the Windows limits. With nothing arriving, it reconnects after 6 s without a new picture. It allows 15 s when frames still arrive but keyframes don't help, 20 s when nothing arrives at all (the blackout ride-out), and 35 s in all.

**A busy decoder no longer drops frames silently**
- When the TV's decoder had no free input slot within 10 ms, the frame was thrown away without a trace. The frames after it then smeared, and no keyframe was asked for.
- The TV now waits up to 250 ms for a slot (the decode queue's lateness limit). If no slot frees up, the frame counts as damage: recovery holds the picture and asks for a keyframe.

**Updates get past blocked GitHub servers**
- Windows has had this since v1.75. When api.github.com or github.com doesn't answer within 6 s, the TV now tries GitHub's other servers. The certificate is still checked for the real host name.

**Small fixes**
- Closing the stream screen now also shuts the session down from its view model. Before, that code pointed at a field that was never set.

**Not tried on real hardware.**

## v1.79

From a photo of v1.78 on the Android TV: the certificate error was gone, and the connect got one step further, to "Push notification websocket failed to open". Android TV only.

**PSN's push notification connection opens on Android**
- Sony's push notification server leaves out one of its certificates. Windows fetches the missing one itself. On Android, the engine rebuilds the chain itself, starting from the certificate file curl uses.
- It asked curl where that file was. curl only reports its built-in path, and since v1.78 there isn't one (before that, the path couldn't be opened on the TV). So the chain couldn't be rebuilt, and the connection failed every time.
- The rebuild now uses the file curl really reads, the one PSRelay writes when the app starts.
- If this connection still fails, the message on screen now says why (curl's error, or the HTTP code).
- CI's emulator check now fails if the chain rebuild has no certificates to work from.

**Not tried on real hardware.**

## v1.78

From a photo of v1.77 on the Android TV: every connect through PSN failed within a second with "Problem with the SSL CA cert (path? access rights?)". Android TV only.

**PSN's HTTPS finds its certificates on every TV**
- Since v1.67 curl looked for its CA certificates at one fixed path, /data/data/io.psrelay.tv/files. That's only where the app's files live for the TV's main profile. On a TV with more than one profile (Google TV), or anywhere the app's files live elsewhere, curl couldn't open the file, so asking PSN for the PS5 failed at once.
- PSRelay now tells curl where the file really is when the app starts, for every connection libchiaki makes. No path is built in any more.
- If the TV's own certificate store can't be read, the file still gets Mozilla's list, so Sony's servers are still trusted.
- If a certificate error still happens, the message on screen now names the certificate file and whether it could be read.
- CI's emulator check now fails unless curl is reading the file PSRelay wrote.

**Not tried on real hardware.**

## v1.77

From the 7 Dec 02:06–02:15 logs: the drops were one-way. For 10–20 s nothing this PC sent reached the PS5, while the PS5's packets kept arriving. Windows and Android TV both.

**A one-way drop mid-stream reconnects**
- After such a stretch, the PS5 closed the stream with "Server shutting down". libchiaki treats that as the PS5 being put to rest, so PSRelay didn't reconnect and showed "Your PS5 ended the stream".
- PSRelay now counts every resend and every ack from the PS5, on both the video and the control connection. If the PS5 closes the stream after 3 or more resends and at least 2 s with no ack, that counts as a dropped connection. PSRelay reconnects, and the summary says "The connection to your PS5 dropped" and how long nothing got through.
- A PS5 that's put to rest while the connection is healthy still ends the stream as before.

**The hole punch waits out a 20 s outage**
- PSRelay now keeps checking a route for about 20 s before giving up. It was 6 s.
- In a one-way outage the PS5 keeps checking because our answers don't reach it. Taking the PS5's route after 1.5 s, as v1.76 did, only moved the failure on to the next step, so v1.77 doesn't do that any more. That route is still used if the full 20 s pass with no answer to PSRelay's own checks.
- The 0.0.0.0 skip from v1.76 stays.
- Through PSN, the retries from v1.76 (5 tries, 10 s and then 20 s apart) come on top of this.

**Not tried on real hardware.**

## v1.76

From the 7 Dec v1.74 stream: the stream itself held up for 77 minutes, but only 2 of 6 connects through PSN got through, and a bitrate change at 01:55 ended the stream when PSN couldn't reconnect. Windows and Android TV both.

**The hole punch uses the route the PS5's own checks prove**
- In every failed attempt the PS5's connection checks reached this PC from its public address, every 0.5 s, and PSRelay answered them. The PS5 never answered PSRelay's own checks, though, and libchiaki only accepts a route when one of its own checks is answered, so it gave up after 6 s ("PSN found your PS5 but couldn't open a connection"). In the attempts that worked, the PS5 answered within 0.3 s.
- Now, when PSRelay's checks get no answer, the route the PS5's checks came in on (and that PSRelay answered) is used: after 2 of them over 1.5 s, or when the wait would otherwise end. The log says "using that route".
- The PS5's "0.0.0.0" address is skipped. Sending to it failed (Windows error 10049) on every try.

**More retries, sooner**
- Through PSN, a connect that hasn't shown a picture yet now gets 5 retries before PSRelay gives up. That includes a connect PSRelay restarts itself after a settings change. It got 2 before.
- After a failed reconnect through PSN, PSRelay waits 10 s and then 20 s (it was 15, 30 and 45 s).
- The engine now exits 1 s after it has deleted its PSN session. Every attempt used to sit out the full 9 s limit after it ended, which added about 10 s to each retry.

**A real reason when the video connection can't open**
- When the data connection's hole punch failed, the stream ended as "Unknown". It now says PSN couldn't open the video connection, and the summary shows "PSN couldn't connect you to your PS5".

**Not tried on real hardware.**

## v1.75

Updates get through when the internet provider blocks some of GitHub's servers. Windows.

**"Couldn't reach GitHub" on a working connection**
- On 6 Dec the test laptop stayed on v1.72 and never saw v1.73 or v1.74. Its provider (Algérie Télécom) silently drops connections to the GitHub servers that DNS gives for api.github.com and github.com (140.82.121.x), while GitHub's other servers and its download hosts connect fine. A traceroute dies inside the provider's network; no proxy or VPN was involved.
- When api.github.com or github.com doesn't answer within 6 s, PSRelay now tries GitHub's other front-end servers for that host, the ones that answered from the blocked laptop first (3 s each), and keeps using the one that answers for the rest of the run. The connection still uses the real host name, so the certificate is checked for api.github.com exactly as before. Downloads already come from GitHub's download hosts, which weren't blocked.
- The error now says why it couldn't connect (for example "timed out"), and a failed update check or install is written to the log. Before, v1.72 logged nothing.

**A refused update token no longer blocks updates**
- The repository is public, so the token saved under Settings → System → Update access isn't needed. When GitHub refuses it (expired, or no longer allowed), PSRelay asks again without it. Only when that fails too is the token error shown.

## v1.74

Faster and steadier connects through PSN. From the 6 Dec tests, where reconnects through PSN took 15 to 65 s over a link that blacks out for 7 to 16 s about once a minute. Windows and Android TV both (the changes are in the shared libchiaki and in each app's PSN connect).

**10 s less on every PSN connect**
- After the PS5 accepted the control connection's login, libchiaki waited for the PS5's session id before opening the data connection, 10 s at most. Through PSN the PS5 only sends that id after the data connection is open, so every PSN connect sat out the full 10 s (14:17: login at 32.6 s, data connection started at 42.0 s).
- Through PSN the login's success now ends that wait. The session id is still waited for after the data connection opens, as before (it comes about 1 s later).

**The registration "Ack instead of expected reply"**
- libchiaki sent a request to the PS5 again as soon as any other message came back. The PS5 acknowledges a request before it answers, so libchiaki took that Ack for a wrong answer and sent the registration a second time under a new message number while the PS5 was answering the first. At 14:19 the registration then failed and the whole PSN connect had to be redone.
- Now a message that isn't the answer is set aside and the answer is waited for. A request is only sent again when nothing at all comes back. A local test that plays the PS5 (an Ack, then the answer 300 ms later) shows libchiaki's own code sending the request twice and PSRelay's once.

**Blackouts during the connect are ridden out**
- Each step of the PSN connection to the PS5 (opening it, the registration, the session request, the control connection's request) gave up after 3 s with no answer, so a blackout at the wrong moment failed the connect. They now keep asking (every 1 to 4 s) for up to 20 s, the length of blackout the stream itself rides out since v1.72. The registration gets 30 s in all (it was 10 s).

**The data path is kept open until the stream starts**
- Between the data connection's hole punch and the stream's handshake nothing was sent on that path, and a late check from the PS5 could sit in the socket where the handshake would read it as a broken answer. A small thread now answers the PS5's checks and, when the path has been quiet for a second, sends our last answer again, until the handshake starts. The log says how many it answered and refreshed.

**Fewer round trips to Sony**
- libchiaki fetched the PSN session's state 3 or more times per connect only to write it to a verbose log. Each could stall for up to 27 s when the route to Sony stalls. They're skipped.
- Router discovery (UPnP) now runs while PSN creates the session instead of before it: about 2 s saved on every connect and reconnect. (v1.47 tried this and could hang; libchiaki now wakes both waits.)

**Not tried on real hardware.**

## v1.73

The feature pull requests from the roadmap, brought up to date with v1.72's loss recovery (unchanged). Every risky one is off by default or only switches on where it can work. **None of this has been tried on a real PS5 yet.**

**HDR10 output (Windows)**
- With Video codec on HEVC HDR, the picture goes out as true HDR10 when Windows' *Use HDR* is on for the screen the stream is on, tone mapped to its peak. Otherwise it's tone mapped to SDR, so it never looks washed out. SDR streams are untouched.
- New setting: Streaming › *HDR output* (Auto, Off). It only shows with HEVC HDR.
- Android TV: for HEVC HDR, the TV's decoder is told the stream is HDR10.

**DualSense haptics, adaptive triggers and motion controls (Windows)**
- With a DualSense connected when the stream starts, the PS5 is told it's a DualSense: haptics (over USB; rumble over Bluetooth), adaptive triggers, light bar, player lights and the PS5's intensity settings. The triggers are freed when the stream ends. Other controllers keep plain rumble.
- Motion: gyro and accelerometer from a DualSense, DualShock 4 or Switch Pro Controller.
- New settings: Streaming › Controller › *DualSense features*, *Motion controls* (both on, as in chiaki-ng).

**Microphone (Windows)**
- Party and game chat from a DualSense's own mic (USB) or Windows' default microphone. Every stream starts muted, like a PS5. The DualSense's mic button or *Mic* in the Control Center unmutes it. The device is only open while unmuted.
- New settings: Streaming › Sound › *Microphone*, *Start with the mic* (Muted by default). No echo cancellation yet: use a headset or the DualSense.

**Latency measurement (Windows)**
- Every 5 s the log gets a LATENCY line: where each frame's time went (network, queue, decode, pacing, draw, swap), median, p95 and worst. It costs a few numbers per frame.
- *Latency test* (Streaming › More streaming options, **off by default**): a marker that lights while a button is held, button-to-picture timing, and a per-frame CSV with the logs. The procedure is in docs/latency-test.md.

**Bitrate climb-back**
- Android TV now has the automatic refresh Windows has had since v1.64: when the PS5's target stays under 60% of the asked bitrate on a clean network for 2 minutes, a fresh session starts at a quiet moment (at most 3 per stream, 10 minutes apart).
- An experiment, **off by default** and not in Settings: `"exp_bitrate_nudge": true` under `stream` in config.json tries Takion's DEBUG/BITRATE message when the target stays low. What the PS5 does with it is unknown.

**Other**
- The README describes the current app.
- CI's Windows download for each pull request now includes the streaming engine, so changes can be tried before a release.
- The burst-loss replay gets a climb-back scenario (`cut_then_clean`).

## v1.72

From the v1.71 test on 6 Dec. The keyframe asks, loss reports, the 15 s grace and the measured-rate reconnect worked. The link itself kept falling off a cliff (15:12, then again 15 s after the reconnect at 15:14), each time to about 1 Mbps whatever the bitrate was.

**Auto bitrate keeps the rate after a sudden cliff**
- v1.71 stepped down after every drop, 30 → 25 → 20 Mbps, which cost picture quality and didn't prevent the next cliff.
- Now it only steps down when loss built up while pictures still came, as in the 14:17 spiral: 2 of the last 4 STATS samples (20 s) before the drop had lost packets or frames. A drop out of a clean stream keeps the rate. With fewer than 2 samples it can't tell and steps down as before.
- Windows and Android TV use the same rule.

**A fresh PSN session after a reconnect**
- At 15:15 PSN refused the hole punch's accept with HTTP 403, though the PS5 had answered in 3 s. The engine deleted its PSN session last, in libchiaki's cleanup, and the 4 s shutdown limit often ended it before that: the old session was left behind.
- The engine now deletes its PSN session first, right after the stream stops (or after a PSN connect that failed), and through PSN the shutdown limit is 9 s, so the deletion can finish. The log says "PSN session deleted in … ms".

**Fewer keyframe requests**
- Between 15:16 and 15:25, v1.71 asked for 61 keyframes in 9.5 minutes, often several within a few seconds while loss was only 1 to 5%. On a link carrying about 12 Mbps each keyframe is a burst of data, which likely made the picture choppier.
- Requests are now at least 2.5 s apart (they were 1 s apart). While damage lasts, retries come 2.5 s and then every 3 s after the first ask, instead of 1 s and then every 1.5 s. Other Remote Play apps ask about every 3 to 4 s.
- On-and-off damage asks only when at least half of its frames were damaged (it was a third). Smears that the PS5 heals by itself no longer get a keyframe on top.
- The cost shows in the replay: when only a keyframe can heal the picture and one gets lost, the damage lasts longer (up to about 5 s in an 8 s burst, from 3 s).

**Short blackouts are ridden out instead of reconnecting**
- A path test on 6 Dec (15:47 to 16:02, no stream running) found the international link between your ISP and the PS5's carrier going silent about every 50 to 60 s, for 7 to 16 s each time. A reconnect through PSN costs 15 to 65 s, so v1.71 turned every 7 s blackout into a minute without a picture.
- When nothing at all comes from the PS5, the engine now keeps the session for up to 20 s (it reconnected after 6 s). As soon as frames come back it asks for a keyframe, and the usual freeze checks start again from there. After 20 s of silence it still reconnects. A picture frozen for more than 35 s in all always reconnects.
- libchiaki: when a router on the route answers "unreachable", Windows made the next receive fail and that ended the session at once. Those errors are now waited out for up to 30 s. The PSN control channel now allows 30 s of receive errors (it was 10 s).
- Through PSN, PSRelay's own "stream stalled" check now waits 25 s, so it doesn't step in before the engine does.
- In the replay (5 blackouts of 7 to 16 s in 5 minutes): no reconnects, and a clean picture about 0.1 s after packets return. The v1.71 rule reconnected 5 times, with 150 s in all without a picture.
- How long the PS5 itself keeps a silent session alive is unknown. Another Remote Play app saw the console stop answering after about 30 s.

**Not tried on real hardware.**

## v1.71

Fixes for the first v1.70 test on a PS5 (6 Dec, through PSN at about 92 ms), where the stream lagged badly, froze and reconnected twice, then gave up.

**Keyframes when loss comes and goes**
- At 14:17 Wi-Fi loss came on and off for about 15 s. Each clean frame between damaged ones ended the damage, so it never lasted the 1 s PSRelay waits mid-loss, and **no keyframe was ever asked for** while fps fell from 30 to 11.
- Damage and loss less than 1 s apart now count as one stretch. Once a stretch has lasted 1 s and at least a third of its frames were damaged, PSRelay asks for a keyframe, then again after 1 s, then every 1.5 s. A keyframe, or a clean second, ends the stretch.

**Keyframes, not a reconnect, when every frame fails**
- When FEC can't rebuild a frame, or its reference is missing, it never reaches the decoder. At 14:17 (15% loss) and 14:19 (about 75%) every frame failed, so nothing asked for a keyframe, and the freeze check read "no video arriving" and reconnected after 6 s, while the PS5 was still sending a frame every 33 ms. A reconnect through PSN costs about a minute.
- PSRelay now counts every frame the PS5 starts sending, whole or not. Once no frame has reached the decoder for 1 s while frames keep coming, it asks for a keyframe, then after 1 s, then every 1.5 s, without waiting for a frame to carry the request. While frames keep coming at 10 or more a second, the freeze check asks for keyframes for up to 15 s before it reconnects. A link that is down, or a stream that fades to a trickle (as another app's did on the same PS5 at 14:34), still reconnects after 6 s.
- STATS lines now show `idr_asked` (keyframe requests sent) and `frames_seen`.

**Loss is reported a little sooner**
- Lasting loss used to need 5 reports with loss in a row, so one clean 200 ms report started the count again. At 14:17, 38 reports with loss were held back over about 10 s. Now 5 of the last 6 count (10 of the last 12 while the PS5 is below 90% of the asked rate). A short blip is still held back, and both bitrate floors stay.
- Reporting sooner than that would cut the rate on everyday 1 s Wi-Fi bursts down to the 30% floor in the replay, so it doesn't.

**Auto bitrate reconnects near what the stream carried**
- After a drop, the reconnect now asks for the stream's busiest 5 s in the last two minutes plus 25%, rounded up to 5 Mbps, when that's lower than one step down. It never goes below 15 Mbps. On 6 Dec a 40 Mbps stream that carried 9 to 16 Mbps reconnected at 35, then at 30. It would now reconnect at 25.

**Reconnects through PSN wait longer after a failed attempt**
- At 14:19 a reconnect failed at PSN registration (the PS5 sent an Ack where PSRelay expected its reply). The next try started 8 s later, the PS5 never answered its hole punch, and the stream gave up. Back-to-back PSN sessions seem to leave the PS5 unable to answer for a while.
- After a drop, reconnect attempts that fail before the picture now have their own allowance (3, or your Auto-reconnect setting if higher), and through PSN they wait 15, 30, then 45 s. Drops still count against the usual limit.
- A failed PSN registration is now tried twice more, 1 s apart, on the same connection before PSRelay gives up on it, so the whole PSN connect doesn't have to be redone. Why the PS5 sent an Ack there is still unknown.

**8 MB network receive buffer**, up from 2 MB.

**Android TV** gets the same keyframe rules (shared code), the same loss reporting (shared libchiaki patch), the measured-rate reconnect and the longer PSN waits.

**Burst-loss replay** has two new scenarios modelled on the 6 Dec log: `spiral_1417` (on-and-off loss growing to about 15%, 30 fps, 1 FEC packet per frame) and `cliff_1419` (75% loss at once for 10 s). With v1.70's code the spiral got no keyframe and the cliff reconnected after 6 s. Now the spiral gets 4 to 13 keyframes and the cliff heals without a reconnect.

**Not tried on real hardware.** The tests and the replay cover these rules. The real PS5 test is next.

## v1.70

**Keyframes come sooner in a long loss burst**
- v1.69 asked for a fresh keyframe every 1.5 s while damage lasted, starting 1.5 s in. Now the first ask comes 1 s into the damage, the next 1 s later, and then every 1.5 s. A keyframe or a clean frame starts the count again.
- In the first second of a loss burst it still doesn't ask, because a short burst usually heals on its own and its keyframe would likely be lost too.
- Outside loss bursts, damage that lasts now gets asked about again after 1 s instead of 3 s.
- In the burst-loss replay (below), an 8 s burst where only a keyframe can heal the picture now stays damaged at most 2.2 s. That was 3.2 s with v1.69 and 8.5 s with v1.68.
- This applies to Windows and Android, which use the same code for it.

**The bitrate can't collapse in bursty loss any more**
- Repeated 10 to 20% Wi-Fi bursts kept telling the PS5 to cut its rate, down towards about 2 Mbps. Now PSRelay stops reporting loss to the PS5 once another cut would take it below **30% of the rate you asked for**.
- While the PS5 is below 90% of the asked rate and climbing back, loss has to last 2 s, not 1 s, before it's reported, so short bursts don't undo the climb.
- This works alongside Auto bitrate. Auto bitrate picks the rate to ask for between streams, and the floor stops the PS5 dropping far below it during a stream.
- In the replay's congested scenario, the lowest rate went from 4.8 to 13.6 Mbps (out of 38.8 asked).
- This applies to Windows and Android, since they share the libchiaki patch.

**New check: burst-loss replay**
- `scripts/loss_replay.py` plays a simulated stream under bursty Wi-Fi loss through the engine's real frame-recovery code and libchiaki's real loss-report filter. The link and the PS5's encoder are models, not a PS5.
- The tests now guard both fixes above: keyframes arrive during a sustained burst, and the rate never drops below 30% of the asked rate.

**Fewer GitHub Actions minutes per release**
- The Android TV app used to be built three times for a single push. It's now built once, by the release itself, which still won't publish unless that build and its start-up test pass. To check Android changes between releases, run the Android TV workflow by hand.

**Not tried on real hardware.** Nothing here has been tried on your PC or the Shield yet. The tests and the replay cover the keyframe timing and the bitrate floor.

## v1.69

**Auto bitrate (Windows and Android TV, on by default)**
- PSRelay now learns the highest bitrate your connection holds, separately for each console at home and through PSN. The Bitrate setting becomes the most it asks for ("Bitrate (at most)"). You can turn it off in Settings → Stream (Auto bitrate).
- **A drop mid-stream** steps it down 5 Mbps straight away, for the reconnect and the streams after it.
- **Lasting damage** steps it down at the end of the stream. That means on average 6 or more frames FEC couldn't repair every 10 minutes, over at least a minute of play.
- **10 or more clean minutes** step it back up, towards your setting. It never goes below 15 Mbps, and streams under a minute don't count.
- Picking a bitrate in the Control Center starts learning again from that rate.
- **What it can't do:** change the rate in the middle of a session. libchiaki has no message that asks the PS5 for a new rate mid-stream. The PS5 still manages its own target inside the asked rate, and v1.64's auto refresh still restores it when it stays low.
- **Honest caveat from your last two streams:** the PS5 was only sending 7 to 15 Mbps when the loss hit. So the drops came from loss on the path (other traffic or Wi-Fi), not from PSRelay asking too much. Auto bitrate makes drops less likely when the rate is the problem, but it can't remove loss on the network.

**The picture recovers sooner from long loss bursts**
- In your last streams, a burst of 10 to 20% loss left almost every frame broken for 6 seconds or more, and PSRelay asked the PS5 for a fresh keyframe only once. The freeze check then reconnected, which takes 25 to 35 s through PSN.
- Smart frame recovery now asks for a keyframe again every 1.5 s while the damage lasts, even while loss goes on. Before, it waited for the loss to end.
- This applies to Windows and Android, which use the same code for it.

**Fewer reconnects (from your streams of 5 Dec, which kept reconnecting)**
- **A frozen picture with video still arriving gets keyframes first.** Several reconnects started while frames were still arriving and some were still repaired, but the picture was stuck on a broken chain of frames. Only 2 keyframe requests were made across 6 frozen runs. After 6 s without a new picture, PSRelay used to reconnect, which took 53–62 s through PSN and sometimes failed. Now, if video is still arriving, it keeps asking for a keyframe once a second for up to 15 s before reconnecting. One keyframe fixes the picture in a fraction of a second. If no video arrives at all, it still reconnects at 6 s.
- **Retries through PSN wait longer each time (4, 8, then 12 s).** Two retries 32 s apart failed at PSN registration and at the PS5's answer. The PS5 seems to need more time between sessions. This applies to Windows and Android.
- **The summary names every reason.** It used to show only the last failure ("Your PS5 didn't answer through PSN"), which hid that the picture had frozen several times before it. It now adds "Before that: The picture froze (3×)". The app log also records the engine's own reason for each reconnect, instead of "stopped unexpectedly (code 2)".
- **The Wi-Fi link is now logged while you stream:** signal, access point, channel and link rate, written every 10 s and only when something changes. Your loss bursts came 1 to 2 minutes into almost every new session, with no fixed period. The next log will show whether they line up with the signal dropping or the PC switching to another access point. It reads Windows' cached state, so there's no scan and no cost to the stream.

**Reconnecting shows a screen, not black**
- **Windows:** Reconnect in the Control Center, and PSRelay's own refresh of a stuck-low bitrate, now show the reconnecting screen while the old session closes and the new one connects. That's the same screen as a drop (End Stream is there). Before, it was black for 5 to 30 seconds.
- **Android TV:** a drop no longer shows a dialog over a black picture. The TV goes back to the home screen's reconnecting screen (the same one as Windows) and reconnects by itself. It follows the same rules as Windows: up to 3 tries within 2 minutes, a short wait between tries, and 4 s through PSN so the PS5 can close the old session. A new PSN sign-in token is used each time. The stream menu's Reconnect works the same way.

**Sharper by default**
- Windows: Sharpening & scaling now defaults to **FSR 1.0**, and existing "Sharp" settings are switched to it once.
- Why: "Sharp" only sharpens when the picture is scaled, so at 1080p on a 1080p screen it did nothing. FSR's sharpening (RCAS) always works, and that's most of the crisper look you noticed in other apps. If you had deliberately picked Sharp, pick it again in Settings and it stays.
- Android TV keeps Standard as the default until FSR has been seen working on a Shield. You can already turn FSR 1.0 on in Settings.

**Logs: detailed where it matters, small on disk**
- All logs together (PSRelay's own, the engine's and chiaki-ng's) are kept 14 days and at most 200 MB. The oldest go first, and today's are never deleted. Before, the engine and chiaki-ng logs were never deleted.
- During a lossy minute, libchiaki wrote the same warning for every frame, hundreds of lines a minute. Same-shaped lines beyond 5 in 2 seconds are now written once as "… N more like: <line>", so the counts are kept.
- The engine log stops at 64 MB a day; after that only PSRelay's own lines are written.
- New in the log: every auto bitrate decision and why, and why each reconnect happened.
- **Not turned on:** libchiaki's "verbose" level. It logs every network packet, which would bury what matters and could cost stream performance.
- **Android TV:** session logs are capped at about 16 MB each, the same burst collapsing applies, and at most 5 logs and 40 MB in all are kept.

**Android TV parity, so far:** Auto bitrate, the reconnecting screen and the log rules now match Windows. Still Windows-only: the in-stream Control Center, the performance overlay and the end-of-stream summary.

**Not tried on real hardware.** Nothing in this release has been tried on your PC or the Shield yet. CI builds both, and the tests cover the auto bitrate rules (the same cases on Windows and Android), log retention, line collapsing and keyframe timing.

## v1.68

**Connecting through PSN on Android TV, second round**

v1.67 got past signing in to PSN, then stopped at "Connecting through PSN" with "(Network error)". I compared PSRelay's Android code with chiaki-ng's own fix for PSN connections on Android (chiaki-ng pull request #854, "Remote Play over PSN on Android"). Its certificate half was already in v1.67; this release adds its other two fixes, which only change the Android build:
- **The TV's own network address.** The PSN connection tells your PS5 which address to reach the TV on. libchiaki took the first network interface Android listed that was up, which on a TV box can be a second network or a VPN that doesn't reach the internet. It now uses the address Android actually sends internet traffic from (without sending anything to find it).
- **Watching the connection's sockets.** To open a path through routers, libchiaki can open dozens of sockets at once. On Android it watched them with `select()`, which can't handle a socket numbered 1024 or higher, and an app with a web page open (PSRelay's home screen) has many open files. It now uses `poll()`, as chiaki-ng does on Android and on the Switch.

**If it still fails, the screen says exactly where.** The error now names the step that failed (asking PSN for your PS5, waiting for your PS5 to answer, opening the connection) and libchiaki's own last error message. A photo of that screen is enough for me to find the cause.

**Not tried on the Shield yet.** CI builds it and runs its tests and the emulator start-up test (which still checks HTTPS to Sony's servers), but a real PSN connection needs your PS5. I can't say for sure these two fixes are the cause of your error: chiaki-ng's pull request doesn't say which error each one fixed, and the v1.67 screen didn't say which step failed.

## v1.67

This release includes the fixes from the first try of v1.65 on the Shield (there was no v1.66 release).

**Connecting through PSN on Android TV**
- v1.65 stopped at "Connecting through PSN" after 2 seconds with "Couldn't connect to your PS5 through PSN". The cause: the code that talks to Sony during a PSN connection (libcurl, inside libchiaki) had no list of trusted certificates on Android, so every request to Sony's servers was refused before it started. On Windows it uses the Windows certificate store, which is why Windows never had this. PSRelay now gives it Android's own trusted certificates (the ones the TV's apps trust).
- PSRelay also ships Mozilla's list of trusted certificates next to Android's own (an older TV box can have outdated ones), and curl reads the one file for every connection. If a Sony server leaves out a certificate in the middle of its chain, PSRelay fetches it from the address the server's certificate names, checks it leads to a trusted root, and keeps it, the same repair chiaki-ng does for one of these connections.
- CI checks this on every build: the emulator connects over HTTPS to each of Sony's servers a PSN connection uses, through the same code, and no release goes out if one fails. (A first version of this fix loaded the certificates but still failed that check, so it was never released.)
- If a PSN connection still fails, the message ends with the exact error (for example `(Host is down)` or `(Timeout)`), and the common ones explain what to check, as on Windows.

**Fits the TV**
- The home screen and Settings were laid out as if the TV were a small 960×540 window (the Shield's pixel density), which squeezed the settings and pushed buttons off the edge. They're now laid out at 1920×1080, as on a PC in full screen.
- The stream shows only the picture: no touch-screen controls and no on-screen buttons over it on a TV. The stream menu is still on a held Options or Back.
- The button prompts follow the controller you're actually using, not the first one Android lists. Before, they could show numbered buttons and "Start" with a DualSense in hand.
- The connect screen's tip names the TV's stream menu instead of the Windows Control Center.

**The Android TV stream now runs the Windows engine's picture pipeline**
- **FSR 1.0 on the TV.** Settings → Streaming → Sharpening & scaling → **FSR 1.0**. It's the same FSR code the Windows engine runs (AMD's EASU upscaler and RCAS sharpener, shader for shader; a test fails the build if the two ever differ), with the same **FSR strength** and **FSR grain filter** settings, plus **Upscale to** (Screen / 2K / 4K). The picture is built at your TV's real resolution: on a 4K TV the PS5's 1080p is upscaled to 4K by FSR, not by the Shield's scaler, even though Android draws its own menus at 1080p. Nothing waits for the screen's refresh: each picture is drawn the moment the decoder hands it over. **Standard** (the default) leaves the scaling to the TV box, as before.
- **Smart frame recovery**, Settings → Streaming → **Recovery** (Off / On / Strong), the Windows engine's frame-by-frame decision unchanged (the same code, checked by a test): after a lost frame, the last good picture stays up instead of smears, for at most 1/4 s (1/2 s on Strong), and the PS5 is asked for a fresh keyframe if the damage lasts.
- **The network never waits for the decoder.** As on Windows, frames go into a queue and a separate thread feeds the hardware decoder. Before, the thread receiving packets waited for the decoder, so a slow moment there could lose packets. If decoding falls more than 1/4 s behind, the backlog is dropped, the last good picture stays up and a keyframe is asked for (Windows' rule).
- **Stream log:** every 5 s the stream log gets a stats line (frames in and shown, Mbps, round trip, losses, frames recovery hid, frames dropped here), and FSR logs its sizes and how many pictures a second it draws. That's what to look at after the first try on a real TV.
- Fixed a possible freeze when the stream screen closed: the decoder took the same lock twice while shutting down (a bug in the Android code PSRelay started from).

**Different from Windows, said plainly**
- **How damage is spotted.** On Windows, the decoder (FFmpeg) says when a frame was decoded against a picture that never arrived, so recovery hides exactly the damaged frames. Android's hardware decoders don't say that. On Android a frame counts as damaged from a loss until a keyframe, or until about two round trips later (the time the PS5 needs to hear about the loss and stop referring to the missing picture). So recovery may hide a clean frame or two that Windows would show, and the 1/4 s cap is what limits it.
- **FSR doesn't step down by itself** on a slow chip yet (Windows does). If the picture stutters with FSR on, choose Standard. FSR is also off for **HEVC HDR**, which it would turn into a non-HDR picture.
- **Still Windows only:** the Control Center, the performance overlay, the stream summary and the automatic bitrate refresh. The TV keeps the hold-Options / Back stream menu (Reconnect / End Stream).

**Not tried on the Shield yet.** CI builds it, runs its tests and starts it on an emulator (which has no hardware decoder or PS5). The FSR shaders were compiled and run on a test picture with the same shader language Android uses; on a real TV they haven't run yet.

## v1.65

**Android TV looks and works like the Windows app**
- The Android TV app now opens on PSRelay's own home screen, the same page as on Windows: your consoles as cards, the console's details below, the Settings gear top right, the PS5-style notifications and prompt bar. Same controls: Cross confirms, Circle (or the remote's Back) goes back, Triangle moves to the gear, Square opens a console's own menu. The prompts show ✕/◯/△/▢ for a PlayStation controller and A/B/X/Y for others (including the Shield controller).
- **Adding a console** is the same step-by-step flow: sign in to PSN, find your PS5 on the network (or type its IP address), enter the code from **Link Device**, done. Consoles on your PSN account can be added from anywhere, without a code.
- **Connecting through PSN, away from home**, as on Windows: a console added from your PSN account connects through PSN, and a console paired at home connects through PSN when it doesn't answer on the network. The connect screen shows the same steps (waking the PS5 from rest mode at home; signing in, then connecting through PSN away from home). If it can't connect, it says why, with **Try Again**.
- **PSN sign-in** now keeps what PSN connections need (your sign-in tokens), encrypted with a key that never leaves the TV's Android Keystore. Your password still only goes to Sony. If you signed in with v1.63 or v1.64, sign in once more (Settings → Consoles & Pairing).
- **Settings** is the same full page, with the settings that apply on a TV: resolution (720p/1080p), frame rate, bitrate, codec and picture fit; looking for consoles on the network; colour and background; software update; restore defaults. Defaults come from the Windows app: 1080p, 60 fps, HEVC, 30 Mbps.
- **Updates** work as on Windows: PSRelay checks a few seconds after it starts, and Settings → System → Software update installs the new APK (Android asks you to confirm).
- **Different from Windows, for now:** the PC-only settings (upscaling/FSR, picture colour, lowest lag, recovery, overlay, volume, Wi-Fi mode, decoder, MTU, reconnect timings, button mapping, diagnostics, full screen) aren't shown on the TV, because the TV app doesn't have those features yet. The stream itself still uses the v1.63 stream screen with its hold-Options menu (Reconnect / End Stream), not the Windows Control Center. There's no stream summary after a stream, and v1.64's automatic bitrate refresh is Windows only. The network search uses a broadcast only, not Windows' address-by-address search.
- **Not tried on a Shield yet:** CI builds the APK, runs its tests, starts it on an emulator, checks that the home screen loads and answers the controller, and takes a screenshot. Pairing, PSN connections and streaming need a real PS5 and haven't been tried with this version.

## v1.64

From the 4 Dec 14:59 stream log (v1.61). Not yet tried on a stream.

**The bitrate fixes itself after a bad patch of Wi-Fi**
- What happened: twice, something else on the network made the Wi-Fi lose packets for a while (the round trip rose from 91 to about 130 ms). PSRelay's stream only used 9–13 Mbps at the time, so it wasn't the cause. The PS5 still cut its bitrate five times in 90 seconds (38.8 down to 9.1 Mbps), then again down to 2.6 Mbps. When the Wi-Fi was fine again it never climbed back: five minutes with no loss at all, and it only moved by ±5%.
- **A floor:** once the PS5 is at half the bitrate you asked for (20 Mbps of 40), PSRelay stops telling it about loss, unless the loss is severe (15% or more, a connection really failing). Lowering PSRelay's bitrate can't fix loss caused by other traffic, so the PS5 now stops at about 15–20 Mbps instead of falling to 2.6.
- **Back to full rate on its own:** nothing in the protocol asks the PS5 to raise its bitrate again, but a fresh session starts it at the full rate. So when the PS5's target has stayed below 60% of what you asked for, with a clean network (no loss reported, round trip back to normal) for 2 minutes, PSRelay starts a fresh session by itself, the same as Reconnect. It waits for a quiet moment (a menu, a pause, a still scene) so the few seconds of reconnecting land where they matter least. After 10 minutes it doesn't wait any longer. You don't need to do anything.
- At most 3 times per stream, 10 minutes apart, so a network that keeps failing doesn't reconnect in a loop. After that, PSRelay shows the old note suggesting Reconnect.
- The stream report counts these refreshes (`auto_refreshes`), and the stats show the loss reports that reached the PS5 (`loss_sent`) next to the ones held back (`loss_held`).
- Android TV gets the floor (it shares libchiaki). The automatic refresh is Windows only for now.

## v1.63

**PSRelay for Android TV (NVIDIA Shield), first version**
- A new download next to the Windows zip: `PSRelay-v1.63-androidtv.apk`. Install it on the Shield with the Downloader app or `adb install`. Later versions are offered inside the app, and Android asks once to let PSRelay install them.
- It streams a PS5 on your home network. Pair it once with the PS5's PIN: **Sign in to PSN** on the pairing screen fills in your account ID (Sony's own sign-in page; PSRelay keeps only your account ID and online ID, no password or token). Typing the account ID by hand still works.
- It runs on the same libchiaki as Windows, with all of PSRelay's fixes, including v1.61's steadier bitrate.
- Out of the box: 1080p, 60 fps, H.265 at 40 Mbps, as on Windows. The video decoder asks for low-latency mode and logs whether it got it.
- **In a stream:** hold Options (0.6 s) or press Back for a menu: Back to game, Reconnect, End stream. End stream needs a second press. Back no longer ends the stream at once. A short Options press still goes to the PS5.
- Menus show ✕/◯ for a PlayStation controller and A/B for others.
- **Not in this version** (they come later): connecting through PSN away from home, the Control Center, smart frame recovery and stream reports. It's built from chiaki-ng's Android app, so its screens look like chiaki-ng's rather than PSRelay's Windows design for now.
- **Not tried on a Shield yet:** CI builds the APK, runs its tests and starts it on an emulator (no PS5 there). The first real stream will show the decoder, the controller mapping and the latency.

## v1.62

Not yet tried on a stream.

**A sharper picture with Picture fit: Stretch**
- On a 16:10 screen (1920×1200), Stretch draws the PS5's 16:9 1080p picture about 11% taller to fill the screen. That resampling softened every frame: on 4 Dec the soft picture was Stretch, and going back to Fit fixed it. Fit is still the sharpest choice: the picture is shown pixel for pixel with a thin bar at the top and bottom.
- Stretch only enlarges the height, and by a little. FSR's upscaler (EASU) is built for enlarging evenly and resampled the width too. Stretch now uses a Lanczos filter, which leaves the width untouched and only enlarges the height, followed by the same FSR sharpening.
- Measured on the real engine in CI, on coloured HUD text and red/blue text: Lanczos keeps 115–119% of the 1:1 picture's fine detail (with sharpening) against FSR's 104–105%, for about the same ringing (the halo of over-sharpening).
- **Unknown until it's tried on the stream:** the drawing time on your graphics chip.

**Also**
- FSR's upscaler now only runs when the picture really is drawn larger than it arrives. The engine logs the picture size and the drawn size once per stream.

## v1.61

From the v1.60 stream logs (4 Dec) and every engine log since 28 Nov. Not yet tried on a stream.

**The bitrate dropping on its own**
- The PS5 picks the stream's bitrate itself, from the loss PSRelay reports every 200 ms. A report with loss can cut it by about a quarter, and it only climbs back about +20% at a time, after minutes of reports with no loss at all. No message libchiaki knows asks it to go back up.
- On v1.60 two blips cost two cuts: a 2-second Wi-Fi hiccup (38.8 to 30.4 Mbps), then a few packets lost in menus (30.4 to 23.3 Mbps). In menus there are so few packets that 4 lost ones read as 20% loss.
- PSRelay now tells the PS5 about loss only when it lasts: more than 1% for a full second. A blip is still repaired as before (error correction, keyframes); it just isn't reported as congestion, so the bitrate stays put and can climb back. Real congestion is still reported in full, and the PS5 backs off as it should.
- The stream stats count the blips that were held back (`loss_held`).
- The PS5 has also cut its bitrate twice with no loss reported at all (v1.51, v1.53). That's its own decision and PSRelay can't prevent it.

**Reorder timing back to v1.59's**
- v1.60 gave every gap in the video packets its own full 16 ms wait. In a burst those waits stacked up, whole frames were dropped, and the run of damaged-frame reports came right before the first cut. v1.59 held its bitrate better, so its timing is back: a gap's wait starts when the packets behind it arrive.
- The `video_late` count stays, so the next logs show whether that timing loses packets that arrive just late (the occasional brief hitch on v1.59).

## v1.60

From tonight's v1.59 stream logs. Not yet tried on a stream.

**Fewer quarter-second freezes (the stutter on v1.59)**
- The stutter was the picture freezing for about 270 ms about once a minute. Each freeze came from a video frame missing two pieces at once, more than the PS5's one spare piece per frame can repair. Drawing, decoding and frame rate were as good as v1.54.
- v1.56 changed how long the engine waits for a video packet that arrives out of order. A second gap right after a first one got no wait at all, so a packet held up a little longer than its neighbours (common through PSN) could miss its frame. v1.60 goes back to libchiaki's own timing: every gap gets its full wait. That costs at most 16 ms, and only in that rare case.
- A new `video_late` count in the stream stats shows how many packets still arrive after their wait, so the next logs show whether this was the cause.

**Live round-trip time**
- libchiaki measured the round trip once, while connecting, and never again. The "ms" in the overlay and the Control Center, the stream report, and smart recovery's keyframe timing all used that one number for the whole stream.
- It's now measured all the time, from how long the PS5 takes to acknowledge PSRelay's own messages (about once a second), and smoothed. The connect-time value is still in the stats, as `rtt_start_ms`.

**Connecting through PSN while the PS5 is in rest mode**
- A PS5 waking from rest took about 30 s to join the connection, then longer than libchiaki's next 30 s wait to send its connection details. The attempt failed, and each retry made a new connection that the waking console ignored. Another Remote Play app, tried a few minutes later, waited it out and connected.
- Each wait is now 50 s. The connecting screen says it can take a minute or two from rest mode.
- The engine log now names each step the PS5 reaches ("PS5 joined", "PS5 connection data"; never their contents), so any future failure shows how far the console got.

**Also**
- The engine log notes when End stream is armed and when it's cancelled.

## v1.59

Menu and navigation changes from a design review of the app and the in-stream Control Center. They follow the PS5's own menus instead. Not yet tried on real hardware.

**Nothing ends by accident**
- **End stream asks first.** The first Cross shows "Press again"; the second ends the stream. Anything else (Circle, moving, or 3 seconds) cancels it. The PS5's own Power button opens a menu rather than acting at once.
- **Down from a card never lands on End stream.** From Bitrate or Picture it goes to Reconnect, which is what applies them.
- **Circle on the reconnecting screen no longer ends the stream.** It reminds you that End Stream is there.
- **Remove console, Sign Out and Remove Token ask first**, with Cancel focused, like Restore defaults already did.

**One language, true help**
- The same names everywhere: **Recovery** (was "Hide glitches"), **Wi-Fi mode**, and the Control Center's **Overlay** (was "Stats").
- **Volume** is now in Settings → Streaming, under Sound.
- The Controls help said to hold Options "for about a second" (or PS); it's just over half a second, and Options only.
- **Nintendo Switch controllers** get their own button hints in the Control Center (B to select, A for back).

**Fewer presses**
- After changing Bitrate or Picture in the Control Center, the card says **"Reconnect to apply"**, and Cross takes you straight to Reconnect (13 presses down to 8).
- **L1 / R1** (Q / E on a keyboard) switch Settings categories.
- Settings reopens on the setting you last used.
- Streaming and Network & Recovery say plainly that changes apply to your next stream.

**Motion and legibility**
- The Control Center now slides away as gently as it arrives. With Windows' animations turned off it appears and disappears at once, and the app's moving background holds still.
- Dialogs open faster (260 ms).
- A press with nowhere to go gives a small bump, so it never looks ignored.
- Bigger Control Center captions and labels, and brighter, larger help text in Settings.

## v1.58

- **Priority boost now covers libchiaki's network and sound threads.**
  - With "Priority boost" on (the default), the engine's render, decode and input threads already ran as game threads under Windows' multimedia scheduler.
  - The thread that receives packets, rebuilds frames and hands them to the decoder didn't, and neither did the one that decodes sound. Both ran at normal priority, so a busy PC could delay a frame or a sound packet before the boosted threads ever saw it.
  - Both are now boosted, once each, the first time they deliver data. Off still means off.

## v1.57

Engine tuning from a read-only audit of its per-frame path, each item checked against the code. Nothing here has been measured on a stream yet.

The audit found that the hot path was already efficient where it counts:
- hardware-decoded frames go to the graphics chip with no copies;
- no per-frame waits for the GPU or cache flushes;
- a swapchain depth of 1;
- the decoder is set for low latency.

What it changes:
- **Fix: smooth pacing (mailbox mode) added a delay to every frame, even on a steady network.**
  - Each frame waited for one frame interval after the previous present() had *returned*, which included drawing and the swap. So the wait grew a little every frame and settled at its maximum (2 x jitter, up to 3/4 of a frame).
  - The rhythm now follows the frames' own schedule. On a steady network there's no wait, as the setting always meant.
- **Fix: jitter was measured on the wrong clock.** It used the time the render thread woke up, which also includes its own present and vsync stalls. That inflated the jitter in the overlay and the pacing buffer above. It now uses when each picture arrived from the network.
- **Fix: drawing the Control Center's blur could permanently lower upscaling.** The menu draws the picture blurred in four passes, and that time counted as the upscaler being too slow. About 3 s in the menu on a weak graphics chip could step FSR down for the rest of the stream. The menu's drawing no longer counts.
- **The Control Center's text is lighter to draw.** While the menu is open it redraws every second (live stats) and on each key press, and each redraw made and threw away a Windows font for every text item and icon. Fonts are now made once and reused.
- **The engine opts out of Windows power throttling ("efficiency mode").** Windows 11 can run a background or battery-powered process on slower cores with coarse timers. Only the render thread was protected; the network, decode and sound threads weren't.

## v1.56

A second round of fixes from a code audit, each one checked against the source. None has been measured on a stream yet.

**Network (libchiaki, the PS5 protocol library)**
- **Fix: frames sent with no error-correction data counted as a lost packet.** libchiaki gives such a frame a pretend error-correction unit that can never arrive. It then told the PS5 one packet was lost for every such frame, even when the frame arrived complete. That's the same kind of false loss report the PS5 cuts the bitrate on. It's left out now. Tested on libchiaki's own code: a complete 5-unit frame now reports 0 lost (it was 1).
- **Fix: waits for missing video packets stacked up.** A missing packet is waited for up to 16 ms. That wait started when the queue reached the gap, not when the packets behind it arrived, so two losses close together cost two waits back to back. It now starts when the gap is first known.
- **Fix: a video packet arriving just after that wait was thrown away** and counted as lost, even if its frame was still being built. It's passed on now. Older frames and duplicate units are still ignored by the receiver.
- libchiaki's queue lookup (`peek`) now accepts an empty slot for its result. Its own crypt re-check passed one, which would crash if that path ever ran.
- **Fix: a control message the PS5 resent was never acknowledged again**, so it kept resending it. It's acknowledged now.

**Engine**
- **Fix: frame pacing could show a damaged frame without Smart recovery checking it.** This happened when a newer frame replaced the held one during the pacing wait. Smart recovery now checks that frame too.
- **Fix: output lines from different threads could run together**, which made a quit reason or a stats line unreadable to PSRelay. Each line is now written in one go.
- **Fix: opening the Control Center didn't release a held stick or trigger**, so the character kept moving until some input changed. The game now gets an idle controller the moment the menu opens, and the real one back when it closes.
- **Fix: a normal end could be reported as a crash.** A later error could overwrite the exit code of a stream that had ended normally, and PSRelay would then reconnect. The first reason now sets both the quit message and the exit code.

**App**
- **Fix: pressing End Stream during a Reconnect could bring the stream back.**
- **Fix: the frame-rate grade counted the connecting time as 0 fps.** A 6-minute PSN stream could get a lower grade and a false "Frames were dropped" tip. The averages and minimum now use only the time with a picture.
- **The summary grades against the settings in use after a Control Center change and Reconnect**, not the ones the stream started with.
- **Fix: deleting an `exp_*` key from config.json didn't end that experiment.** The key now goes back to its default.
- **No disk or interface work while streaming.**
  - Control Center changes (each volume step, for example) are kept in memory and saved once, when the stream ends.
  - The first-frame save no longer runs on the thread that reads the engine's output.

## v1.55

Fixes from a code audit, each one checked against the source. None of them has been measured on a stream yet.

- **Fix: on Smart recovery over PSN, a fresh keyframe was never asked for.**
  - A damaged picture is held for up to 250 ms (Smart) while PSRelay waits for a clean one.
  - A keyframe was only requested once damage had lasted the round trip + 250 ms (340 to 410 ms over PSN), so the hold always ended first and the request never went out. Smearing then lasted until the PS5 refreshed on its own.
  - Now the request goes out just before the hold ends (or at round trip + 250 ms, if that is sooner), still at most once every 3 s and not while packets are still being lost.
- **Fix: lasting damage played as a slideshow.** After a hold ended, the next damaged frame started a new 250 ms hold, so about 4 frames a second were shown. Now, once a hold has run its course, damaged frames are shown (as intended) until a clean frame or keyframe arrives.
- **Fix: keyframe requests were not rate-limited after decode errors.** Every frame that failed to decode asked the PS5 for a keyframe, which could be one request per frame. Each keyframe is a large burst of data. Requests now go out at most once a second.
- **Fix: the same corrupt frames were reported to the PS5 again and again.** libchiaki reports from the last complete frame onward, and that only moves on success, so while frames kept failing every new frame re-sent the same range, a bit longer each time. Now only frames not reported yet are reported.
- **Fix: video packets that had arrived were thrown away when the reorder queue filled.** After a long loss burst, the packets waiting behind the gap were freed instead of passed on, leaving error correction less to rebuild the frame from than had actually arrived. They are now passed on in order. Duplicates and too-old packets are still dropped.
- **Fix: the sound-packet counter was updated without its lock** while the 200 ms loss report to the PS5 read and reset it.
- Tests: the recovery decision is compiled from the engine source and checked; the libchiaki fixes are checked against the real chiaki-ng v1.10.1 code (corrupt reports sent once, including across frame-number wrap and after a long clean spell; overflowed packets handed on in order, duplicates still dropped).

## v1.54

- **Lighter drawing: the colour layers are enlarged with Spline36 instead of EWA Lanczos.**
  - The PS5 sends colour at half resolution, and PSRelay enlarges it on your graphics chip.
  - PSRelay never chose a filter for that step, so libplacebo used the most expensive one it has, the same as for the picture itself.
  - On 3 Dec that took 5.2 ms of the 8.4 ms each frame took to draw on a Radeon 820M, more than everything else together.
  - Spline36 looked the same in a zoomed preview of coloured game text and red/blue edges. Bilinear was cheaper still, but softened fine colour detail.
  - The saving will be measured on the next stream (the "GPU passes" line).
- **Fix: hand-edited experiment settings were undone.** The `exp_*` keys in config.json (for A/B tests; not in Settings) were written back with the old value when a stream started, if PSRelay was open while the file was edited. config.json now wins for those keys.

## v1.53

- **Fix: sound dropped when a packet was lost or arrived out of order, even with a backup copy on hand.**
  - Each sound packet from the PS5 carries a new 10 ms frame, plus backup copies of the two frames before it. One lost packet should therefore cost nothing.
  - libchiaki (the PS5 protocol library from chiaki-ng v1.10.1) handled the new frame before the backup copies. It then gave up on the missing frame at once and had Opus invent a replacement. The real copy, next in the same packet, was thrown away as too late.
  - A packet that was only out of order lost its sound the same way.
  - These short blips never showed as dropouts in PSRelay's stats, which is why sound could cut out with zero underruns logged.
  - Now the backup copies are used first. A frame that is still missing is waited for until 4 newer frames have arrived (40 ms) before it is invented.
  - Tested on libchiaki's own code:
    - stock: one lost packet, two packets swapped, or a packet 20 ms late each cost a frame, and three lost in a row cost three;
    - now: none of these costs a frame, except the one frame with no copy left when three are lost in a row.
- STATS carry `audio_concealed` (sound frames invented because the real one was missing) and `audio_late` (real frames that came after that). The stream summary has both.

## v1.52

- **No sound drops at the very start of a stream.** Sound used to start about 0.35 s before the picture, while the connection was still switching over. On 2 Dec a 124 ms pause in delivery at that moment emptied the cushion twice, which were the only two drops in an 8-minute stream. Sound now starts with the first picture.
- **The sound cushion starts at 80 ms** and holds there for the first minute, instead of starting at 40 ms and growing only after a drop.
- **The cushion no longer shrinks below what the connection needs.** It never eases below 60% of the longest pause between sound packets in the last 2 minutes (40 to 80 ms). On 2 Dec a 40 ms cushion met 97 ms pauses, and the queue fell to 5 ms from empty.
- **GPU time per drawing step** is logged (first at 10 s, then every 30 s). This shows which part of the upscaling costs the most, before a lighter picture path is built.
- Settings: the help for 30 fps explains the trade-off (clearer in motion, less smooth).

## v1.51

- **Fix: the PS5's bitrate collapsing with no real packet loss** (2 Dec: 37 → 2 Mbps over 10 minutes).
  - Every 200 ms libchiaki tells the PS5 how many packets were lost, and the PS5 lowers its bitrate when that number is high.
  - For sound packets it worked the count out from sequence numbers. When one packet arrived late, or twice, it reported the whole window as lost instead of none.
  - With little video moving (menus, a paused game), sound is most of the traffic, so one late packet reported 27–31% loss. The PS5 cut its bitrate by about a quarter each time and never recovered.
  - Late and duplicate packets now count as received. A wrap of the 16-bit sequence counter no longer looks like a huge loss either.
  - Real loss is still reported as before.
- **Fewer audio dropouts.** PSRelay kept a fixed ~40 ms of sound queued, so a pause in the sound packets longer than that (short loss bursts on the PSN route) ran the sound out: about 3 to 15 dropouts a minute on 2 Dec. The cushion now adapts:
  - it grows by 20 ms after each dropout, up to 100 ms;
  - it eases back 10 ms a minute once the sound has been clean for a minute;
  - the limit before old sound is skipped grows with it, so the burst that follows a pause is played instead of dropped.
  Sound lags the picture by at most 60 ms more, and only after dropouts.
- **No click when sound resumes:** it fades in over 5 ms instead of starting mid-waveform.
- **Upscale to 2K/4K never builds a picture larger than your screen.** On a 1920×1200 screen, 2K was drawn at 2560×1440 and shrunk back down. That took 24 ms a frame on a Radeon 820M, longer than the 16.7 ms a frame gets at 60 fps, and it stuttered until PSRelay stepped it down. FSR now upscales the 1080p stream straight to your window. On a 2K or 4K screen that is still 2K or 4K.
- **FSR no longer switches itself off quietly partway through a stream.** The check for slow drawing added up every slow frame of the whole stream, so on a graphics chip near its limit FSR stepped down to plain scaling after a few minutes without saying anything (2 Dec, at about 23:28). Slow drawing now has to be sustained, about 3 s more slow frames than fast ones, and a step-down tells you.
- The stream summary records the audio cushion. STATS carries `audio_target_ms`, plus the longest pause between sound packets and the lowest queue level in each interval, which show why the sound ran out.

## v1.50

- **Stops retrying a connection that never started.** The reconnect limit only counted failures from the last 2 minutes. Through PSN each failed attempt takes 35–65 s, so the count never reached the limit and PSRelay kept retrying forever (19 attempts on 2 Dec). Until the stream has shown a picture, every failed attempt now counts, and PSRelay stops after the limit and says why. Once a stream is playing, an occasional drop still reconnects as before.
- **The connecting timer keeps counting** after a failed attempt, instead of freezing on the retry screen.
- **"Your PS5 didn't answer through PSN" now says to check the PS5's network cable or Wi-Fi first.** On 2 Dec every attempt failed this way because the PS5's Ethernet cable was disconnected.

## v1.49

- **Fix: PSN connections stuck on "Waiting for your PS5 to answer"** (v1.47–v1.48). v1.47 started looking for UPnP support on your router at the same time as the PSN session request, to save about 2 s. Inside libchiaki both steps wait on the same wake-up signal, and it wakes only one of them, so one step could miss the other's signal and the connection waited until it timed out. They run one after the other again, as in v1.46.
- The connection test before the stream is back to libchiaki's own 10 pings, waiting up to 1 s for each (v1.47 had shortened it), until it's tested on real hardware.

## v1.48

- **Asks before searching your network.** PSRelay used to send a discovery message across your home network every 15 seconds without asking. It now asks once: **Allow** looks for your PS5 straight away; **Not Now** never searches, and PSRelay connects to the consoles you added and through PSN. Change it any time in Settings → Network & Recovery. Searching every address on the network now only happens while you're adding a console.
- **Recommended settings for this PC** says what it will check and waits for **Start Check** instead of starting on its own.
- **Mouse works like the controller:**
  - ‹ now lowers a setting (it used to raise it, like ›);
  - clicking an option selects it;
  - right-click during a stream opens the Control Center;
  - right-click or the mouse Back button closes it.
- **Lighter on your PC while streaming:**
  - controller changes are checked 4 times a second instead of 30 (button presses aren't affected);
  - no latency pings during a stream;
  - nothing is drawn while the window is minimised;
  - less busy-waiting between frames.
  Not measured for heat or battery on real hardware yet.
- Removed a leftover step that re-applied old chiaki-ng settings on Reconnect.

## v1.47

- **Connect via** (press Square on a console → Console Options): Automatic, Home network or PSN.
  - **PSN** connects straight through PSN and doesn't search your home network first.
  - **Home network** never falls back to PSN.
  - **Automatic** works as before.
  - PSRelay also remembers the PS5's PSN ID after the first lookup, so later PSN connects skip that request.
- **Faster PSN connects** (measured from your 30 Nov – 2 Dec logs):
  - Router discovery (UPnP) now runs alongside the PSN session request instead of before it. It took 2.1–2.5 s on every connect and found nothing on most home routers, so this saves about 2 s.
  - The connection test before the stream sends 6 pings and waits at most 0.6 s for each, instead of 10 pings and 1 s each. Through PSN, 2 to 7 of the 10 pings went unanswered, and each one cost a full second.
- The connection log now times every step, so slow steps can be found.
- **2K and 4K now always mean 1080p from the PS5, upscaled on this PC**. The PS5 is never asked for 2K or 4K through PSN.
  - A saved 1440p or 4K setting from an earlier version becomes Stream resolution 1080p plus Upscale to 2K or 4K. Before, it asked the PS5 for that resolution, got refused, and wasted a connect every time.
  - The Control Center's Picture choices now read "2K upscaled" and "4K upscaled", and work the same way.
- The failing first attempt was the PS5 refusing 1440p through PSN on every connect. v1.46 already fixed the cause: Reconnect wiped PSRelay's memory of that refusal.

## v1.46

- **Upscale to 2K or 4K** (Settings → Streaming → Upscale to: Screen / 2K / 4K). The PS5 keeps sending 1080p, which works through PSN, while PSRelay builds the picture at 2560×1440 or 3840×2160 with AMD FSR 1.0 (its upscaler and sharpening).
  - On a 2K or 4K monitor or TV, FSR fills the screen at its own resolution.
  - On a smaller screen, such as a 1920×1200 laptop, the bigger picture is fitted back down (supersampling): edges and fine lines come out smoother and crisper. It can't add detail the PS5 didn't send.
  - If your graphics chip can't draw it fast enough, PSRelay steps down by itself (4K → 2K → your screen's size), says so in the picture, and the stream summary shows what was used.
- "Resolution" is now "Stream resolution", the size the PS5 sends. Asking the PS5 itself for 1440p or 4K moved under More streaming options ("Ask the PS5 for"), since PS5s refuse it through PSN
- **See what bitrate your PS5 is aiming for.** The PS5 regularly reports the bitrate it's encoding at; PSRelay now reads it.
  - The Control Center's "Right now" card shows "PS5 aiming for 28 of 40 Mbps", in amber when it's far below what you asked for. A soft, blocky picture after a network hiccup is usually this: the PS5 lowered its rate and kept it low. Reconnect restores it.
  - The stream summary's Bitrate tile shows what the PS5 aimed for, and how low it went.
  - The "picture quality dropped" note now goes by the PS5's own target when it reports one, so menus and quiet scenes (which need little data) no longer count.
- **Reconnect no longer retries a resolution your PS5 refused through PSN** (such as 1440p) unless you picked a resolution in the Control Center first. Before, every Reconnect spent a failed connect on it before falling back to 1080p.

## v1.45

- **PSRelay tells you when the PS5 is holding the picture back.** After a network hiccup, the PS5 lowers its bitrate and sometimes never raises it again, even once the connection is perfect. On 2 December it peaked at 25-31 Mbps before two loss bursts, then sat at about 11 Mbps for the rest of the stream: a fuzzy picture whenever things moved. PSRelay now notices this (a peak under about half the earlier one, two minutes after the loss stopped) and shows a note in the stream: "Picture quality dropped after a network hiccup… choose Reconnect to restore it". A reconnect starts the PS5's encoder fresh at your bitrate. It isn't done automatically, because through PSN reconnecting takes 15-40 seconds
- Notes like this now appear in the stream picture itself, since the main window is hidden behind the stream
- **Reconnecting through PSN works again.** A Reconnect asked the PS5 for a new session less than a second after ending the old one, while the PS5 was still closing it. It answered "Unknown Ctrl Error", and the automatic retry then failed too (2 December, 15:27). Reconnects and automatic retries through PSN now give the PS5 4 seconds first
- The log says what ended a stream (you, the Control Center, or PSRelay itself), so a stream that stops unexpectedly can be traced

## v1.44

From the stream on 2 December: two freezes of about a minute each, where the connection from the PS5 collapsed (only 1-2 Mbps arriving, hundreds of packets lost every few seconds):
- **Freezes no longer made worse by PSRelay.** During those collapses PSRelay asked the PS5 for fresh keyframes (full pictures, a big burst of data), which only added to the overload and stretched the freeze out. It now never asks while packets are still being lost: if the picture is still damaged once the loss stops, it asks then, and at most every 3 seconds. Waiting frames are thrown away only when they've really waited too long (a quarter of a second), not just because a burst of them arrived at once
- **1440p/4K through PSN isn't retried every time.** Your PS5 refuses 1440p through PSN, and each try added about a minute and a half to connecting. PSRelay now remembers this for that console, connects at 1080p straight away and says so. To try again, choose the resolution in the Control Center and press Reconnect

## v1.43

- **A smoother, better-looking Control Center background.** The game behind the menu was blurred by shrinking it to 1/8 size the fastest way (skipping pixels), then stretching it back. That left jagged, shimmering edges and blotches. It now shrinks in three smooth steps that average every pixel, keeps 16-bit colour so dark scenes don't band, and scales back up smoothly: a clean frosted glass, gently dimmed, like the PS5's own menus
- **Only Options opens the Control Center** (Start, or Menu on Xbox controllers; Esc or F1 on a keyboard). Holding the PS button no longer opens it, so the PS button always goes to your PS5

## v1.42

Easier menus:
- **Readable from the sofa.** On 1080p and larger screens the whole interface is about 20% bigger (50% on 1440p+, double on 4K TVs), and help text is larger and brighter. Small windows stay as they were
- **A simpler Streaming page.** The rows have plain names and one-line help. "Recommended settings for this PC" (the hardware and Wi-Fi check) is at the top. The FSR rows only appear when FSR is on, and frame pacing and thread priority sit under "More streaming options". Some rows were renamed: Upscaling is now "Sharpening & scaling", Present mode is now "Lowest lag" (Off/On), and Smart frame recovery is now "Hide glitches"
- **Finding the Control Center.** Your first three streams show "Hold OPTIONS for the Control Center" ("MENU" on Xbox controllers) at the bottom of the picture for 8 seconds, and the connecting screen shows the same tip with your controller's button
- **PSN sign-in first.** If you aren't signed in, pairing now starts with "Sign in to PlayStation Network (recommended)", where you can sign in or skip. With PSN, PSRelay pairs by itself and you can also play away from home
- **The stream summary can fix what it points out.** When a tip suggests a setting, such as a lower bitrate after packet loss or HEVC instead of H.264, a button applies it in one press. Some captions are now in plain words
- Choosing a console that's already paired asks whether to connect, pair again (e.g. after a PS5 reset) or cancel, instead of starting to pair again straight away
- "Saved" appears once per visit to Settings, not on every press. A missing pairing helper is no longer called a missing "streaming engine". The Control Center's "Click outside the menu to close it" line only shows when no controller is connected

## v1.41

Smoother picture and lower latency:
- **Smart frame recovery now judges each frame.** After a lost frame, PSRelay used to freeze the picture for a fixed 1/4 s (1/2 s on Strong). That froze good frames, and still let smeared ones through when a repaired frame still pointed at the lost picture (the "Could not find ref" smears). Now it watches each frame. A damaged one keeps the last good picture up, and the first clean frame shows at once. If damage lasts longer than the round trip to the PS5, PSRelay asks it for a fresh keyframe (at most once a second). The 1/4 s or 1/2 s limit still stops a long freeze
- **Less waiting on "Smooth".** When your graphics driver doesn't offer mailbox (Smooth's first choice; the Radeon 820M doesn't), PSRelay now uses fifo-relaxed instead of plain fifo. That shows a frame that's slightly late straight away, instead of holding it for a whole screen refresh. Frame pacing no longer waits on top of a mode that already waits for the screen, or delays frames in Immediate. The log shows the present mode actually used
- **Decoding can't fall seconds behind.** If more than 6 frames (100 ms) are waiting to be decoded, PSRelay drops them, asks the PS5 for a fresh keyframe and keeps the last picture until it arrives. It used to let up to 2 seconds build up
- **Gentler sound timing.** Correcting for the PS5's and the PC's slightly different clocks now speeds sound up or slows it down by at most 0.3%, continuously and inaudibly. Before, it switched between ±2%, which could make music wobble. Packets are joined seamlessly, and pass through untouched when no correction is needed
- **Connection timing in the log:** each step of connecting is logged with how long it took, so slow PSN connections can be pinned down

## v1.40

Stability fixes from a code review of PSRelay:
- **Cancel while connecting really cancels.** Pressing Circle while PSRelay was still finding or waking the PS5, or signing in to PSN, didn't stop it: the stream started a few seconds later anyway. Pressing Connect again could then leave a second stream running unseen. Cancelling now stops it at whatever step it's on, with no error screen
- **End Stream during a reconnect is safe.** If you ended the stream just as a reconnect was starting a new engine, that engine could keep running with nothing watching it, and PSRelay then said a stream was "already running"
- **A damaged settings file can't lose your consoles.** Some damaged files stopped PSRelay from starting. Others were quietly replaced with defaults, and the next save overwrote your paired consoles. PSRelay now starts with defaults, keeps the old file as config.bad-<date>.json, and tells you. Settings are also saved one at a time
- **Restore defaults asks first** (with Cancel highlighted), and now covers every streaming and reconnect setting, including Picture fit, Picture colour, the FSR options and volume
- **The engine closes safely.** It now stops the PS5 session before closing sound and freeing the picture threads. Closing them in the wrong order could crash it while exiting, and the crash could look like a dropped stream and reconnect after you had ended it
- **PSN reconnects:** a retried request no longer glues a half-received reply onto the next one. Requests that change something at Sony (starting a session) are retried only when they can't already have arrived, so retries can't create duplicate sessions. A busy Sony server is reported as that, not as "sign in again". Sign-in refreshes happen one at a time
- **Updates:** PSRelay installed on another drive (e.g. D:) now updates. The new version is copied across, since Windows can't move a folder between drives, and the release test now checks exactly that. If an update has to roll back, your previous PSRelay always comes back. Pressing Install twice no longer starts two downloads. A release with missing checksums isn't installed. "The last update didn't install" no longer appears when nothing was installed
- **1440p/4K after a refusal:** a manual Reconnect tries your chosen resolution again, instead of staying on the 1080p fallback for the rest of the session
- The stream summary no longer blames a later failure on the reason an earlier, already-recovered drop ended

## v1.39

- **Settings now keep Picture fit, Picture colour, FSR sharpness, the FSR noise filter and volume.** Saving Settings rebuilt the stream settings from an old list of options, so these five (all added recently) went back to their defaults: Stretch or Vivid didn't stick, and any Settings change reset the Control Center's volume to 100%. Settings now keeps every option, including ones added later

## v1.38

- **No more sound drop-outs about once a minute.** The PS5's audio clock and this PC's sound card never run at exactly the same speed. When the sound card was the faster one, PSRelay's short sound buffer slowly emptied and ran out (a brief gap) roughly once a minute, even on a perfect connection. The buffer now plays 2% slower whenever it runs low, as it already played 2% faster when it got too full, so it stays near 40 ms either way. Moments when the PS5 sends no sound at all (menus, a paused game) no longer count as drop-outs

## v1.37

- **1440p or 4K the PS5 won't stream now falls back to 1080p by itself.** The PS5 can accept a 1440p request and then fail to start its video encoder ("Nagare did not init! AvCap failed to initialize video"), as it did through PSN. PSRelay used to retry the same resolution until it gave up. Now it reconnects at once at 1080p, tells you, and doesn't count it as one of the automatic reconnects. Your saved setting stays as it is, so you can try again another time
- **A stream that never showed a picture is no longer summarised as played** (it was graded "Fair" with "1 min 41 s played")

## v1.36

- **Updating always installs the newest version.** Install used the version found by an earlier check, so if PSRelay had been open since before a new release, it installed the older one (v1.34 instead of v1.35). It now checks again just before installing
- **The old Control Center window can no longer open over a stream.** Whatever asks for it gets the in-stream Control Center
- **FSR 1.0 is now the full pair:** AMD's edge-aware upscaler (EASU) whenever the picture is drawn larger than it arrives, plus its sharpening (RCAS) on the result. On a screen bigger than the stream, or with Stretch below, that's the crispest way to draw it
- **Picture fit: Fit or Stretch** (Settings → Streaming). Stretch fills the whole screen, slightly taller than it should be on a 16:10 laptop. Fit keeps the true shape
- **Picture colour: Accurate or Vivid.** Vivid adds a little saturation (+15%) and contrast (+6%)
- **FSR noise filter** (Settings → Streaming). On, as AMD intended, sharpens detail but not grain. Off sharpens everything, for a stronger, crisper look
- **Hardware decoding:** if the graphics chip's video decoder isn't available (for example while another streaming app is open), PSRelay now says so during the stream, and the summary suggests closing the other app. The log also lists the graphics devices and present modes the engine finds

## v1.35

- **New Control Center, inside the stream.** Hold Options (or PS, or press Esc/F1) during a stream. The menu is now part of the stream window itself, not a separate window on top, so it always appears in front, fits the screen it's on and never steals focus. It follows the PS5's layout:
  - the game keeps running behind it, blurred and dimmed;
  - a header with the console, the connection, your controller, the Wi-Fi band and the time;
  - a row of cards: live frame rate, bitrate and latency; **Volume** and **FSR sharpness** (both change at once); **Bitrate** and **Picture** for the next reconnect;
  - a row of round controls: Resume, Reconnect, Stats, Wi-Fi mode, Recovery, Full screen and End stream.
- **Using it:**
  - controller: D-pad or left stick to move, Cross to choose. Cross on a card lets left/right change its value; Cross again when done;
  - Circle, a tap of Options, Esc or a right-click closes it;
  - mouse: click anything, click outside the menu to close it, scroll over a card to change it;
  - keyboard: arrows, Enter and Esc.

  Changes are saved straight away and show in Settings.
- **Volume** is new: it sets the stream's sound on this PC (the PS5's own volume is unchanged)
- **1440p and 4K streams** (Settings → Streaming → Resolution, and the Control Center's Picture card). On a 1080p or 1200p screen, a 1440p or 4K stream is scaled down to fit. Like supersampling, that brings real extra detail (trees, distant objects, road markings), not just sharpening. It needs more bitrate (try 40–50 Mbps) and a strong connection. If the PS5 won't stream that resolution on your connection, it picks a lower one by itself, and the log shows which one it chose

## v1.34

- **Sound no longer lags the picture.** v1.33's sound buffer refilled after a late packet but never shrank again. After a burst of late packets it stayed around 110 ms for the whole stream (aimed at 40 ms), so sound ran about 70 ms behind the picture. When it has grown, sound now plays 2% faster (a third of a semitone, for a few seconds) until it is back to 40 ms. Nothing is cut, so there's no click

## v1.33

From a real stream's logs (1080p60 HEVC through PSN, 94 ms round trip):
- **FSR 1.0** (Settings → Streaming → Upscaling). AMD FidelityFX Super Resolution's sharpening pass (RCAS), ported from AMD's source. It runs on the final picture, so it works when a 1080p stream fills a 1080p/1200p screen 1:1. There, scaling alone changes nothing, and Sharp and Enhanced look the same as Off. **FSR sharpness** sets how strong it is (AMD's scale; AMD's default 0.2). FSR's upscaling half (EASU) isn't included: when the stream does need scaling, PSRelay's Sharp scaler scales it and FSR sharpens the result. Steps down to Sharp by itself if the graphics chip can't keep up
- **Crackling sound fixed.** Sound had almost no buffer (5 ms), so every late packet was a crackle. Above 50 ms queued, all the queued sound was also thrown away (a gap and a click after each burst). Now 40 ms is buffered: after a late packet it pauses briefly to refill, and only the newest packet is dropped if sound gets more than 120 ms behind
- **The performance overlay is part of the picture now**, not a see-through window over it. A window over the stream makes Windows recompose the whole screen every frame, which on integrated graphics competes with drawing the stream. A logged draw time went from 4.5 to 11 ms and stayed there
- **Latency readouts:** PC latency ignores the first frames after connecting, which used to show several hundred ms. With hardware decoding the decode time is no longer shown on its own: it only measured handing the frame to the GPU. PC latency (arrival to screen) includes the real decode
- **Summary tips:** if the PS5 sent far less than your bitrate setting and packets were lost, the summary suggests a bitrate near what it actually sent (smaller bursts, fewer losses). It also tells you if sound ran out often
- **Diagnostics:** the log records the Control Center opening and closing, overlay changes, the active upscaler, sudden rises in drawing time (with what was on at the time) and sound buffer counts

## v1.32

Bug fixes from a review of how a stream starts, reconnects and ends:
- **Reconnects were being cancelled.** Since v1.24, when PSRelay itself asked the engine to quit (Reconnect in the Control Center, or a reconnect after a drop), the engine said "You closed the stream", and PSRelay took that as you ending it. Only closing the stream window yourself (Alt+F4) ends the stream now
- **Reconnect from the Control Center no longer ends the stream partway.** While the old engine quit, PSRelay saw it exit and counted that as "Stream ended": Wi-Fi performance mode switched off and a summary was started before the new connection. The old engine is now set aside before it's asked to quit
- **No second engine.** Pressing Reconnect at the moment an automatic retry began could start two engines and leave one running
- **Minimising the stream no longer trips the freeze guard.** A minimised window shows no frames, which looked like a frozen picture after 6 seconds. The guard now watches frames arriving from the PS5, not frames on screen
- **The controller keeps working on the reconnecting screen** after you open and close the Control Center during a reconnect (Retry Now / End Stream stopped responding)
- **Button mapping:** after you change a button, focus stays on it instead of jumping back to the top of the list

## v1.31

A pass over every menu, dialog and screen, by controller and mouse, at 1920 x 1200, 1366 x 768 and 1024 x 640. No script errors anywhere; these were fixed:
- **Closing a dialog returns to where you were.** Closing Software update jumped to the first row of Streaming: the System list had been redrawn while the dialog was open. Focus now finds the same item again
- **Down stops at the end of a Settings list** instead of jumping into the categories and switching the page (Controls and Appearance have short lists)
- **Small windows:** on a short window (e.g. 1024 x 640) the home screen's Connect button sat under the button hints, the stream summary ran into them, and the pairing page's last card was off the bottom. The home screen and pairing cards tighten on short windows, dialogs scroll, and the pairing page scrolls the focused card into view
- **Reconnecting while the first connection is still on screen** now swaps its Cancel for Retry Now / End Stream
- **Stream summary:** a PC latency tile (network arrival to display, with decode time), and the connect time moves to the line under the title
- The Appearance category's icon was a clipped half-circle; messages no longer point to an "Advanced" section that no longer exists (it's Settings → System / Consoles & Pairing)

## v1.30

- **New console art** on the home screen's console cards: a PS5 and DualSense silhouette. The app icon and logo are unchanged
- **New controller art** in the "DualSense connected" and "Controller disconnected" notifications

## v1.29

### Lower latency, and numbers to prove it
- **The decoder no longer holds frames back.** libchiaki opened FFmpeg's decoder with default threading, which can include frame threading: several frames decoded in parallel, each one held back for it. The decoder now opens in low-delay mode with slice threading only (software decoding still uses every core within a frame), one thread for hardware decoding, and two spare picture buffers
- **Latency on this PC is measured:** from a frame arriving off the network to decoded, and to handed to the display. In the performance overlay ("PC 12 ms (decode 4)"), the engine's STATS lines and the stream summary
- The first frame logs how the stream tags its colours (range, matrix, primaries), to check for washed-out or crushed pictures

### Control Center
- **Fits the screen:** it's sized to the display and the six tiles share its width, so none is cut off or unclickable (the window was 1100 px wide for about 1270 px of tiles)
- **Frosted glass:** while it's open, the engine draws the stream blurred and dimmed behind it (shrunk and scaled back up through a gaussian filter: two cheap GPU passes, only while the menu is open)

### Reconnecting
- When the stream drops, the full-screen launch screen shows in its place: "Reconnecting to …", what happened, a countdown, and Retry Now / End Stream. The Control Center no longer pops up by itself for this

### Home screen
- **Start (Options) switches full screen.** The focused console's own menu (rename, remove…) moved to Square

## v1.28

- **The sharper-picture fix from v1.26 now actually runs.** The DPI awareness call was placed in WinMain, but the engine's toolchain (MinGW) starts the program at main(), so it never ran: on a 125% display the engine still drew at 1536 x 960 and Windows stretched it. It now runs first thing in main(), and the engine log says which DPI mode it got ("DPI aware: per-monitor v2")

## v1.27

- **Software update always checks again when you open it.** It showed the result of the check PSRelay made when it started, so a release published after that read "You're on the latest version" until Check Now was pressed
- **The Control Center is placed properly** at the bottom of the screen. It was shown but never positioned: the screen list was read as a function ("'list' object is not callable")

## v1.26

### A sharper picture on scaled displays
- On a display with Windows scaling (e.g. 1920 x 1200 at 125%), the streaming engine wasn't DPI-aware, so Windows gave it a smaller "logical" window (1536 x 960): the stream was drawn into that and Windows stretched it back up to the panel. Two resizes in a row made the picture soft, and the upscaler had nothing to work with
- The engine now declares per-monitor DPI awareness and draws at the panel's real pixels. The engine log records the window size in pixels, the display's scaling and the swapchain size when the stream starts and on every resize

### Stream summary
- Averages cover the whole stream: the summary kept only the last hour of samples, so the start of a longer stream was left out

## v1.25

### Stream summary
- **Totals add up across reconnects.** Each reconnect starts a new engine run with its counters at zero, and the summary only kept the last run's (seen: 513 lost frames in the first run, 9 reported). Controller reconnects count only a controller reappearing within one run
- **"Server shutting down" reads "Your PS5 ended the stream"** (it went into rest mode or was turned off), not "The stream ended with an error"

## v1.24

### The Control Center appears over the stream, and the controller drives it
- On v1.23 holding Options did open the Control Center (the logs show every request), but it opened behind the stream window: the stream holds the foreground, and Windows only lets the foreground program hand it over. The engine now allows PSRelay to come to the front when you ask for the menu, and PSRelay puts the Control Center on top with the keyboard
- While the Control Center is open, the engine forwards the controller to it (D-pad, left stick, Cross, Circle, and the other face and shoulder buttons) and gives the PS5 an idle pad, so the game doesn't move behind the menu. PSRelay's own controller reader isn't needed for this, which matters because the engine holds the DualSense while streaming
- Closing the Control Center gives the stream window the keyboard back (Alt+F4, Esc)
- **The Control Center is shown even if placing it fails.** v1.23 placed and showed it in one step that hid errors, so a failure to place it meant it was never shown, though "opened" was logged. The log now says whether it actually appeared on screen

### Alt+F4 ends the stream
- On v1.23 Alt+F4 closed the stream properly, but PSRelay mistook the engine's shutdown for a stall and reconnected (a black screen, then the stream again). PSRelay now ends the stream as soon as the engine says you closed it, and goes back to the menu
- The engine finishes shutting down within 4 s (it has told the PS5 by then); a library cleanup step that hangs no longer keeps it around for 8 s

## v1.23

### No more long freezes after a lost frame
- When a frame arrived too damaged to repair, PSRelay's engine stopped decoding until the PS5 sent a fresh keyframe. On a real stream through PSN, the PS5's control channel answered those requests late or not at all: the picture froze for up to a minute (59 requests in one freeze)
- Now, like chiaki-ng's default, the damaged frame is reported to the PS5, which re-references good frames, and decoding carries on. Smart frame recovery holds the last good picture for the brief smear (up to 1/4 s, 1/2 s on Strong)
- **Freeze guard:** if no new picture reaches the screen for 6 seconds during a stream, the engine ends it and PSRelay reconnects straight away

### Black screen while the stream kept running
- Frames were counted as shown even when Windows gave the engine nothing to draw into, so the stats said 60 fps over a black screen. Only frames that reach the screen count now (STATS: unshown=). If nothing can be shown for 1 s the swapchain is resized, after 3 s it's rebuilt

### Reconnecting properly
- **Ending or reconnecting tells the PS5.** Reconnect and Disconnect killed the engine outright, so the PS5 kept holding the old session and the next connection got no answer for 30 s. PSRelay now asks the engine to end the stream (it tells the PS5 and PSN), and only kills it after 5 s
- **The engine always exits within 8 s of ending.** It could hang in a library shutdown step; PSRelay then waited minutes for its no-video timer before reconnecting

### Controls and the stream window
- **Alt+F4 ends the stream** reliably, handled by the stream window itself, and closing the window always ends the engine (it could hang in a shutdown step and stay running)
- **Esc or F1 opens the Control Center** from the keyboard. Holding Options or PS is logged (how long it was held), so a Control Center that doesn't open can be traced
- **The mouse pointer hides** over the stream when the controller is used, and comes back as soon as the mouse moves

### Accurate numbers, readable logs
- Lost frames are counted once (libchiaki recounted the whole range on every failure: "4 million lost" in one freeze), the network's losses are no longer also counted as dropped on this PC, and each loss burst counts as one episode
- Repeated libchiaki log lines are limited to 3 a second, with a count of the rest (one freeze wrote 49,000 lines)
- Engine runs share one log writer, so lines are never cut or written over

## v1.22

### Smooth on laptops without "mailbox" display mode
- A test stream on an AMD laptop GPU showed its driver has no mailbox present mode, so the picture falls back to vsync (FIFO), where each frame waits for the screen's refresh. That backed up the decoder: 130 decoded frames dropped in a few minutes, counted as "lost" though the network lost none
- The decode thread now keeps only the newest decoded picture, and the screen takes it when it's ready for one. The decoder never backs up, the newest picture is always shown, and pictures replaced before they could be shown are counted separately ("superseded"), not as lost
- **Draw time is measured on the GPU** (libplacebo's per-pass timers), so waiting for vsync no longer looks like slow drawing. In v1.21 that wait could make upscaling step down for no reason. If a driver gives no GPU timings, upscaling is left as chosen

### Stream summary
- When streaming in H.264, a tip suggests HEVC: the PS5's H.264 comes in more slices than FFmpeg's decoder is built for (it warns "too many slices"), which can show as artifacts

## v1.21

### PSRelay's engine streams everything; chiaki-ng only pairs
- Every stream (at home and through PSN) now runs on PSRelay's own engine. chiaki-ng is only used to pair a console on your network, and isn't started to stream. A console added through PSN no longer needs an entry in chiaki-ng either
- The menus follow: the streaming-engine choice and chiaki-ng-only options (stream window, renderer, DualSense haptics, chiaki-ng's in-stream menu, touchpad-from-D-pad) are gone. Video decoder is Hardware or Software. Button mappings still work: PSRelay's engine applies them
- Settings → Streaming is grouped into Picture and Smoothness & sharpness; the chiaki-ng row in Consoles & Pairing is now the "Pairing helper"

### Smoother streams
- **Packets keep arriving while drawing is busy.** Decoding moved off the network thread, so a slow frame, a window over the stream or the Control Center can no longer make Windows drop the console's packets (in a test session this caused a 15 fps stretch and dozens of lost frames)
- **No more black flashes:** a frame that can't be prepared is skipped, keeping the last picture, instead of showing an undrawn (black) screen
- **Upscaling steps down by itself** (Enhanced → Sharp → Off) if the graphics chip can't draw frames in time, and says so in the log
- Lost frames are now counted separately: on the network, and dropped on this PC

### Performance settings
- **Smart frame recovery** (Settings → Streaming; Off / Smart / Strong), replacing "Hide broken frames". Smart keeps the last good picture for up to 1/4 s after a frame that can't be repaired, until the PS5 sends a fresh one. Strong holds up to 1/2 s and reports more of the real packet loss to the PS5 (up to 12% instead of 5%), so the console lowers its bitrate sooner on a bad connection
- **Wi-Fi performance mode** (Settings → Network & Recovery, on by default): while streaming, Windows' background Wi-Fi scanning is turned off and the adapter is put in media-streaming mode (Windows WLAN API). Each background scan briefly takes the adapter off your network, which shows up as a regular hitch. Windows undoes both by itself when the stream ends, even if PSRelay closes unexpectedly. The stream summary also says which Wi-Fi band you were on, with a tip on 2.4 GHz
- **Latency** section: Frame pacing moved here, plus **Present mode** (Smooth, or Immediate: a few ms sooner but can tear) and **Priority boost** (on by default: the engine's picture, decode and controller threads use Windows' game scheduling, MMCSS, so other programs can't hold them up)

### In the stream
- **Hold Options (or PS) for the Control Center.** The engine sees the controller directly, so it works whichever window is in front. A short Options press still reaches the game
- **Performance overlay:** a small line of live numbers in the corner of the stream (fps, Mbps, latency, lost/dropped frames, draw time), along the top or down the side. From the Control Center's new Stats tile, or Settings → Streaming. It's a separate click-through window, so the video frames are untouched

### Starting a stream
- **Full-screen launch screen** with a timer
- Through PSN: the UPnP router check waits 2.5 s instead of up to 7 s, and a stalled request to Sony is retried after 6 s instead of 12 s. The engine log now records how long each step of the PSN connection takes

### Menus
- One focus style, glowing in your chosen colour (it was always blue), with the ring and zoom moving together. Hovering console cards with the mouse no longer makes the focus jump
- Without a controller, the bottom bar is plain mouse buttons with **‹ Back** on the left; right-click also goes back

### Stream summary
- Packet loss is the average over the stream, not the worst 0.2-second sample (one bad moment no longer makes a stream "Poor"). New: freezes per minute (frames that needed a keyframe), with tips for lost vs dropped frames
- Controllers are listed once; closing the stream yourself reads "You ended the stream"; a console added through PSN shows "Through PSN" even if it fails early
- chiaki-ng's log is read as UTF-8, so device names in other languages aren't garbled

## v1.20

### Playing through PSN
- Confirmed on real hardware with v1.19: PSRelay's own engine streamed 1080p from a PS5 in another house through PSN (laptop on home Wi-Fi). It took two attempts, which this release addresses
- **A failed PSN handshake now reconnects by itself.** When the PS5's first reply over the new connection got lost ("Could not receive correct RUDP message", "PSN regist failed"), libchiaki reported it as "Stopped", so PSRelay treated it as you ending the stream. It's now reported as an error, so PSRelay retries automatically, and the debrief explains what happened (change to the libchiaki PSRelay builds, `scripts/patch_libchiaki.py`)
- The connecting screen says the PSN step can take up to a minute, so it doesn't look frozen while PSN sets up the direct connection
- **Bitrate in the stream stats and debrief is now what actually arrived.** libchiaki's own figure only updates when the PS5 sends a quality report, and read 0.1 to 0.2 Mbps during a 1080p stream

### Logs
- PSRelay's own log is now one file per day (`logs\psrelay-YYYYMMDD.log`, 14 days kept) and is never renamed. Renaming the 1 MB log could fail on Windows while another PSRelay process had it open, which silently stopped all logging
- Stream summaries and the diagnostics report are written as plain ASCII JSON, so arrows no longer show up as "â†’" in other programs

## v1.19

### When Sony's servers can't be reached
- **PSN sign-in retries:** each request to Sony is now retried up to 3 times on a fresh connection, and the message says what actually failed (timed out, connection reset, ...) instead of only "check your internet connection". Every failure is written to PSRelay's log
- **Connection test in the diagnostics report:** the report now tests how this PC reaches Sony's PSN servers (sign-in, sign-in page, console list, connection sessions and the PSN connection server the engine last used), over IPv4 (3 tries) and IPv6, with connect and secure-handshake times, and Google for comparison. That shows whether the route to Sony is blocked, slow, or only broken over one of IPv4/IPv6
- A console added through PSN now shows **Via PSN** in the top bar instead of "Searching"

## v1.18

### Playing through PSN: requests to Sony that hang are retried
- A user's log (PS5 in another house, another Remote Play app working from the same laptop) showed requests to Sony's PSN servers hanging until the time limit at nearly every step, even with 30 seconds allowed. libchiaki keeps connections to Sony open and reuses them, and never retries, so one silently dead connection was enough to make a whole attempt fail
- PSRelay's engine now retries each request to Sony up to 3 times, always on a fresh connection, gives up on a stalled attempt after 12 seconds instead of waiting it out, connects over IPv4, and doesn't hang on certificate revocation checks Windows can't complete (the certificate is still fully verified). The engine log shows each retry
- These are changes to the libchiaki that PSRelay builds (`scripts/patch_libchiaki.py`); chiaki-ng is unchanged

## v1.17

### Playing through PSN: don't give up on slow PSN servers
- From a user's diagnostics report: the PS5 in another house was reachable and answering, but the connection was abandoned because one of Sony's PSN servers took more than 10 seconds to acknowledge it, which is libchiaki's limit for each request to Sony. PSRelay's engine now allows 30 seconds per request (libchiaki is built with this change)
- PSRelay also allowed only 60 seconds for the whole PSN connection before restarting it, which cut slow but working attempts short. It now allows 150 seconds
- If Sony's servers are still too slow, the connecting screen and the stream summary now say so in plain words, instead of a generic "couldn't connect"
- chiaki-ng can't be changed from PSRelay, so for playing through PSN, use **Settings → Streaming → Streaming engine → PSRelay**

### Finding consoles at home
- PSRelay now also asks every address on your home network directly and broadcasts on every network adapter. Before, Windows Firewall (often on "Public" networks) or a VPN/virtual adapter could hide a console that was right there
- If a paired console got a new address from the router, PSRelay follows it and remembers the new one
- A console added through PSN that turns out to be on your network is offered **Link Now** whichever engine you use

## v1.16

### Appearance
- New **Settings → Appearance**: eight colours (**Blue**, the original and still the default, plus Purple, Teal, Green, Orange, Red, Pink and Silver) and eight backgrounds: **Animated** (the original, default) and seven **still** ones: Midnight, Aurora, Nebula, Dusk, Ocean, Carbon and Black. Previews update live as you move through them
- Still backgrounds don't animate at all, so they use no GPU time. The animated background's light lines follow your colour
- The Control Center uses your colour too

### Smoother, cleaner picture (PSRelay's engine)
- **Hide broken frames:** when a frame is lost beyond what error correction (FEC) can repair, the next frames show smears until the console sends a fresh keyframe. PSRelay now keeps the last good picture instead, for at most a quarter of a second. (The repair itself, Reed–Solomon FEC, and asking the console for a fresh keyframe were already done by libchiaki)
- **Adaptive frame pacing:** PSRelay measures how evenly frames arrive. On an uneven network it shows them on a steady rhythm with a small buffer (twice the measured jitter, never more than 3/4 of a frame). On a steady network the buffer is zero, so it adds no delay. **Lowest latency** turns it off
- **Upscaling:** when the stream is smaller than your screen (1080p on a 1440p/4K screen, or a 720p stream), **Sharp** (default) and **Enhanced** use libplacebo's high-quality EWA Lanczos scaler instead of plain bilinear; Enhanced also removes banding in dark gradients. This is classic high-quality scaling, not AI upscaling
- All three are in **Settings → Streaming**. Stream summaries and diagnostics reports now also record jitter, pacing buffer, FEC failures and hidden frames

### Faster updates
- Updates now download **only what changed**: a small app package, plus chiaki-ng or the streaming engine only when they're new. Unchanged parts are moved over from your current install. A typical update goes from 210 MB to a fraction of that
- The update that installs v1.16 itself still downloads everything once (older versions don't know about parts)
- Releases build faster too: the streaming engine is reused when its sources haven't changed

## v1.15

### Fixed: streams through PSN restarting in a loop, or a black screen
- Through PSN, PSRelay decided a stream had started as soon as **any** network traffic showed up. The console has no local address then, so traffic was counted across every adapter, and ordinary background traffic looked like a stream. A few seconds later, while chiaki-ng was still connecting through PSN, the traffic dipped, PSRelay called it a stall and **restarted chiaki-ng**, again and again. With PSRelay's engine, the same mistake switched PSRelay to its black stream backdrop while the engine was still connecting
- Now a stream only counts as started when the engine says the video started: PSRelay's engine reports its first frame, and PSRelay reads chiaki-ng's own log for the moment the console starts streaming. At home nothing changes (traffic there is measured on the adapter that reaches the console, so it's reliable)
- While PSRelay's engine connects through PSN, the connecting screen shows what it's doing ("Asking PSN for your PS5", "Waiting for your PS5 to answer", ...) instead of a black screen
- Stream summaries no longer count time spent connecting as time played

## v1.14

### Stream summary
- When a stream ends, PSRelay shows a **summary**, GeForce NOW style: how long you played, frame rate (average and lowest, against your target), bitrate, round trip to the console, packet loss, frames lost, reconnects, picture size, codec and decoder, and how long it took to connect, with an overall **stream quality** grade
- **How it ended, in plain words.** You ended it; your PS5 ended it (rest mode or turned off); the network stopped delivering video; Remote Play busy on another device; the console refused the connection; PSN couldn't reach the PS5; or the engine crashed. Each comes with what to try next
- If a stream fails before it starts, the connecting screen now gives the same plain-language reason and tip
- Tips when quality wasn't great: dropped frames, packet loss, reconnects, software decoding or a long round trip, each with what to change
- Full stats come from PSRelay's own engine, which now reports frame rate, measured bitrate, packet loss, frames lost and round trip every 5 seconds. With chiaki-ng the summary shows duration, average bitrate, reconnects and how it ended

### Diagnostics report, ready to share
- **Settings → System → Diagnostics report** (or **Save Report** on a stream summary) writes one text file to your Desktop and copies it: PSRelay, engine and Windows versions, CPU and GPU, the network to your console, your settings, the last streams' summaries, and the end of each log
- **Keys, tokens, account IDs, your PSN name and email addresses are removed** before it's saved, so it's safe to share
- PSRelay now keeps its own log (`%APPDATA%\PSRelay\logs\psrelay.log`): every connect, route, reconnect and stream ending, and any crash inside PSRelay with its details. Stream summaries are kept in `sessions.jsonl` next to it

### Fixes
- PSRelay's engine now exits with a code that matches how the stream ended, so a dropped stream is reconnected automatically instead of being treated as a normal end
- Messages said "chiaki-ng" when PSRelay's own engine was running

## v1.13

### PSRelay's own engine: sound, controller, and play from anywhere
- **Sound:** the console's audio is decoded by libchiaki and played with at most about 50 ms queued. After a network hiccup, stale sound is dropped so it never drifts behind the picture
- **Controller:** every connected controller is read (by button position, like PSRelay's menus) and sent to the PS5 the moment anything changes, checked about every millisecond. Sticks, triggers, all buttons including PS and Create, the DualSense **touchpad** (touches and click) and **rumble** from games
- **Through PSN, from anywhere:** when your PS5 isn't on the network you're on, or you added it from your PSN account, PSRelay's engine connects through PSN with libchiaki's PSN connection code, the same as chiaki-ng's. No port forwarding. The console pairs with your PC over PSN as the stream starts, so it doesn't need to have been paired at home first
- While connecting, PSRelay's progress screen stays up; the stream appears with its first frame
- Choose it in **Settings → Streaming → Streaming engine → PSRelay**. chiaki-ng is still there to switch back to
- Not there yet: DualSense haptics and adaptive triggers, motion controls, the microphone, and Controls → Button mapping (those still apply to chiaki-ng only)

### Fixed: playing through PSN needs a new sign-in (once)
- PSN connections only work with a sign-in tied to an ID for your PC, which PSRelay's sign-in didn't include. That broke playing away from home through PSN, with chiaki-ng too. Sign-in now includes it
- **If you signed in to PSN before v1.13, sign in once more** (Settings → Consoles & Pairing → PlayStation account). PSRelay tells you when it's needed

### Checked in every release
- The engine's controller path is now tested too: a virtual gamepad presses Cross and PS, pulls L2 and pushes the left stick, and the state sent to the console must match. (The picture test from v1.12 still runs.)

## v1.12

### PSRelay's own streaming engine (preview: picture only)
- First stage of PSRelay's own engine, built this way: the PlayStation Remote Play protocol from **libchiaki** (the library inside chiaki-ng), with PSRelay's own decoding and display instead of chiaki-ng's app
- **Video:** decoded with **Vulkan Video** on the graphics card and drawn straight from the decoder's images (no copy) with a Vulkan swapchain in PSRelay's own window, using libplacebo, the renderer mpv uses. Mailbox presenting: the newest frame shows at the next refresh, never queued behind older ones. Software decoding is the fallback if your graphics card or driver can't decode with Vulkan
- Turn it on in **Settings → Streaming → Streaming engine → PSRelay (preview)**. **There's no sound or controller input yet**: those are the next stages. chiaki-ng stays the default, and PSRelay switches back to it by itself for PSN (away) connections and for consoles added through PSN
- Every release now builds the engine and has to pass a picture test before it can publish: a known test video (HEVC and H.264) is played through the engine on a software Vulkan driver, and the rendered frame is checked pixel by pixel
- The engine's log is in `%APPDATA%\PSRelay\logs\engine-<date>.log`

## v1.11

### The stream plays inside PSRelay
- Connect no longer opens a second chiaki-ng window: **the stream plays inside PSRelay's own window**. It moves, resizes and minimises with PSRelay and has no taskbar button of its own
- It's still chiaki-ng's own **Vulkan** renderer drawing straight to the screen. PSRelay doesn't copy the video into its page (that would add delay to every frame): it frames chiaki-ng's borderless window exactly over its own. Nothing runs per frame, only when PSRelay's window moves
- With **Full screen** on, the stream fills the whole monitor, the lowest-latency setup
- **Settings → Streaming → Stream window**: **In PSRelay** (new default) or **Separate** (the old full-screen window)
- **Settings → Streaming → Renderer**: **Vulkan** (default, fastest) or **OpenGL** as a fallback if Vulkan shows a black picture on your PC. OpenGL ES isn't one of chiaki-ng's renderers on Windows, so it isn't offered

### Full screen on the home screen
- The **Full screen** button is now on the home screen, next to the Settings gear (Triangle, then Left). F11 still works. It's no longer in Settings

## v1.10

### Add a PS5 from anywhere, through PSN
- Signed in to PSN, **Pair a Console** lists the consoles on your account, and choosing one **adds it right away: no code, and no need to be on the same network as the PS5**. It connects through PSN
- How it works: chiaki-ng pairs with the console again over PSN every time it connects through PSN, using your account, so it never needs the keys from a pairing done at home. It only needs to know the console's name, which PSRelay now sets up for it
- If a console you added this way turns out to be on your home network, Connect offers **Link Now**: pair it once with the code from the PS5 and it connects directly at home, the fastest way. chiaki-ng can't use the PSN route for a console it also sees at home
- For a PS5 in rest mode, turn on **Stay Connected to the Internet** and **Enable Turning On PS5 from Network** (PS5: Settings → System → Power Saving → Features Available in Rest Mode)

### Full screen
- **Settings → System → Full screen** fills the whole screen with PSRelay, like a console, and remembers it. **F11** switches it from a keyboard

### No controller? Use the mouse or keyboard
- The button prompts at the bottom are now buttons too: click **Back**, **Settings**, **Options** and so on, and they do exactly what the controller button would. Without a controller they show keyboard keys (Enter, Esc, T, Tab) and look like buttons
- Clicking outside a dialog closes it, and a mouse's Back side button works as Back

### Controller notifications
- Connecting a controller shows a PS5-style notification, **"DualSense connected"** (or DualShock 4, Xbox controller…), with its battery level. Disconnecting shows one too. Never shown during a stream

### A cleaner, more polished look
- **New PSRelay logo and app icon** (the window, taskbar and PSRelay.exe), plus the logo in the top bar and on the Settings page
- **Inter typeface** bundled with the app (with its open font licence), so text looks the same on every PC
- Console cards, the home screen details and the status badges were redrawn: new console artwork, info chips under the console name, a play icon on Connect and a count of your consoles

### Fixes
- **Triangle could lose the gear.** A background console scan finishing just after you pressed Triangle moved the focus back to the console card. Focus now stays where you put it
- The glow around a focused console card was cut off at the edges
- **The window showed a floppy-disk icon** (the packaging tool's default) instead of PSRelay's. The app icon is now built into PSRelay.exe and also set on the window, and PSRelay has its own taskbar entry
- At startup the focus could land on the Settings gear instead of your console
- The connecting steps said "Tuning network" while the stream actually checks your network first; the label now matches
- **DualSense haptics** showed neither Off nor On selected on a fresh install; it now shows Off

## v1.9

### Controls
- New **Settings → Controls** page
- **Button mapping**: choose a button, then press the one you want for it. Whatever used that button takes over the old one, so nothing ends up unmapped. Saved per controller, with **Restore Default Layout** to undo
- **Touchpad from D-pad** for controllers without a touchpad (Xbox and others): hold the combination (L1 + R1 + Up by default, or pick another), then the D-pad moves your finger on the touchpad, with adjustable speed
- **Open the Control Center** with **Hold PS** or **Hold View + Menu**. Use the second on Xbox controllers, where Windows keeps the Xbox button for Game Bar
- The streaming engine's own in-stream menu is now **off by default**, so it can't clash with the Control Center (turn it back on in Controls)
- All of this is applied inside chiaki-ng's own input handling, so it adds no extra step, and no delay, between your controller and the stream

## v1.8

### Play away from home
- When your PS5 isn't on the network you're on and you're signed in to PSN, **Connect goes through PSN automatically**. At home PSRelay still connects directly, which is the fastest path, so nothing changes there
- Console cards show **Away · via PSN** when that's how they'll connect, and the Control Center shows the route while streaming
- This uses chiaki-ng's own PSN connection: PSRelay sets chiaki-ng's auto-connect to your console (with fresh PSN sign-in tokens), starts it, then puts auto-connect back afterwards, so opening chiaki-ng yourself later doesn't auto-connect
- Away streams allow up to 60 s to connect (PSN takes longer than home), and network pings to the home address are switched off away from home, since they would only show false packet loss

### Your PSN consoles
- **Pair a Console** also lists the consoles on your PSN account. Ones that aren't on this network say so: pairing has to happen once on the same network as the PS5, after which you can play from anywhere

## v1.7

### Pair without leaving PSRelay
- When you're signed in to PSN, **PSRelay now pairs your PS5 by itself**: choose the console, type the code from the PS5, done. chiaki-ng's pairing window no longer opens
- This is a port of chiaki-ng's own pairing code. Its encryption is checked byte for byte against chiaki-ng's real code, and the paired console is saved where chiaki-ng looks for it, in the same format (checked with Qt itself on Windows)
- If pairing fails, PSRelay says why, using the PS5's own reason (wrong or expired code, Remote Play already in use, and so on), with **Try Again** or **Use chiaki-ng's Pairing Window** as a fallback
- Not signed in to PSN? The Link step offers **Sign in with PSN** first; without it, the last step still uses chiaki-ng's window as before

## v1.6

Built against chiaki-ng 1.10.1's actual source code, which turned up three bugs that would have stopped streaming or ignored your settings.

### Fixes
- **Streams now start.** PSRelay put chiaki-ng's options after `stream <console> <address>`, but chiaki-ng reads everything after "stream" as plain words and takes the last one as the address. Options now come first
- **720p now applies.** chiaki-ng stores resolution as "720p" / "1080p"; PSRelay wrote "720" / "1080", so chiaki-ng ignored it and used 1080p. Frame rate is now stored as a number, as chiaki-ng expects
- **Paired console names are read correctly.** chiaki-ng lists them as "Host: <name>"; PSRelay kept the "Host:" part, so Connect would have said "No configuration found"

### Wake from rest
- Connecting to a PS5 in rest mode now wakes it first ("Waking your PS5… N s"), waits until it's fully on, then connects. That's quicker and more reliable than connecting straight away, failing, and retrying. PSRelay sends the wake-up packet itself, so there's no extra program start

### PSN, handed to chiaki-ng
- Signing in to PSN in PSRelay now also gives chiaki-ng your account (with the same permissions chiaki-ng asks for). Its pairing window then **fills in your account and only asks for the code**, and its PSN remote connection can use your sign-in. Signing out removes it from chiaki-ng too

### Lower latency by default
- **Video decoder now defaults to Auto**, which lets chiaki-ng use the Vulkan path straight into its Vulkan renderer, with no extra copy of each frame. D3D11VA, Vulkan, CUDA and Software are still there. Existing installs that had the old D3D11VA default move to Auto; a decoder you picked yourself is kept
- **DualSense haptics** (Settings → Streaming): haptic feedback and adaptive triggers in games, through chiaki-ng's `--dualsense` option. Needs the DualSense plugged in by USB

## v1.5

### Sign in to PlayStation Network inside PSRelay
- **Settings → Consoles & Pairing → PlayStation account → Sign in** opens Sony's own sign-in page in a PSRelay window. Your email and password go only to Sony, never to PSRelay
- PSRelay keeps your PSN name, your account ID and an encrypted sign-in for your Windows account, so you sign in once. **Sign Out** removes it
- While pairing, **Copy Account ID** and **Copy Code** buttons fill in what the pairing window asks for
- Sony's sign-in page needs a keyboard (or Windows' on-screen keyboard); everything else stays controller-only

### Faster recovery when a stream drops
- If the stream drops, the **Control Center opens by itself**, showing "Stream dropped · retry in N s" with focus on **Retry Now**, so you can skip the wait or stop. Before, nothing was shown until the reconnect finished

## v1.4

### Settings is now a full page
- Settings opens as its own full screen, laid out like the PS5's: **Streaming**, **Network & Recovery**, **Consoles & Pairing** and **System** on the left, their options on the right. Circle steps back from the options to the list, then closes Settings
- **Triangle moves the focus to the Settings gear** (top right) instead of opening Settings straight away; press Cross to open it. Circle takes you back to your console
- **Consoles & Pairing** lists your paired consoles (with on / rest-mode status), **Pair a new console**, and the streaming engine

### Pairing, reworked
- **Pair a console** is now a full-page, step-by-step flow: **Find your PS5** (scans your network by itself and shows each console as a card with on / rest-mode status, or enter an IP) → **Link code** (where to find the 8-digit code on the PS5, typed on screen) → **Pair** → **Done**, with **Connect Now**
- PSRelay finishes on its own once the console is paired, and adds it to your home screen. No Refresh button, no typing the console's name
- One step still uses chiaki-ng's own pairing window: chiaki-ng doesn't offer pairing without it. PSRelay opens it with the code already copied and tells you exactly what to press

### chiaki-ng is built in
- The release zip now includes chiaki-ng (1.10.1, unmodified, with its licence and source link), so there's nothing extra to install. PSRelay always prefers its built-in copy. A release can't be published unless PSRelay finds and uses it

- **Fixed: in-app updates failed with "in use".** The update helper started inside PSRelay's own folder, and Windows won't rename a folder a program is standing in. PSRelay now runs from its settings folder, the helper starts from the updates folder, and the helper retries for a few seconds while leftover processes close
- CI now runs a real update end to end: it starts PSRelay from inside its install folder (like a double-click) and checks that the swap completes
- **If you're on v1.3:** its built-in updater still has this bug, so install the next version by hand once (extract the zip over your PSRelay folder). Updates after that work from inside the app

## v1.3

### Settings behind the gear
- All settings now live under the **gear** at the top right: **Streaming** first, then **Advanced** as its own section below. The separate Stream tab is gone
- **Triangle opens Settings** from the home screen, like on a PS5, and Triangle closes it again. Console options (connect, remove) moved to the **Options** button, as on a PS5

### Controller detection
- PSRelay recognises DualSense, DualShock 4, Xbox, Switch Pro and generic controllers and shows that controller's buttons in every prompt (✕ ○ △ □, A B X Y, and so on). It tells you when a controller connects or disconnects
- Buttons work by position on every pad, so "confirm" is always the bottom face button

### Check hardware & Wi-Fi
- New **Settings → Check hardware & Wi-Fi**: checks whether your graphics card can decode HEVC in hardware, your processor, and your connection to the console (Ethernet or Wi-Fi band, signal, link speed, ping, jitter, loss)
- Shows current vs recommended resolution, frame rate, bitrate, codec and MTU, each with a reason, plus tips (for example "switch to 5 GHz"). **Apply Recommended** or **Keep Current**; nothing changes until you choose

### Adding a console
- **Sign in with PSN**: opens chiaki-ng's Register dialog, where you sign in to your PlayStation account and it fills in your account ID. PSRelay then spots the new console automatically, so there's no need to press Refresh. PIN-only registration is still available
- If chiaki-ng isn't installed, Add Console says so and opens chiaki-ng's official download page, then checks again when you're back

## v1.2

**Fixes PSRelay not starting** after extracting the downloaded zip. v1.0 and v1.1 crashed with "Failed to resolve Python.Runtime.Loader.Initialize": Windows marks every file extracted from a downloaded zip as "from the internet", and .NET then refuses to load the files PSRelay's window depends on. PSRelay now clears that mark from its own folder before starting, the same as Windows' **Unblock** option.

- If the window still can't start, PSRelay shows a plain message with what to try, not a Python traceback
- New `PSRelay.exe --self-test`: checks .NET, the window backend and controller support, writes `%APPDATA%\PSRelay\self-test.txt`, then exits
- Every build is now started in CI with its files marked as downloaded, the way your PC sees them. A release can't be published if it fails
- Release zips include a "HOW TO INSTALL.txt", and release notes start with the install steps (running from inside the zip fails with "Failed to load Python DLL")

**Updating from v1.0 or v1.1:** those versions can't start, so their updater can't run either. Download v1.2 directly this once; later updates install from inside the app.

## v1.1

A small update, mainly so the built-in updater can be tested from v1.0.

- After an update, PSRelay tells you when it reopens whether it worked ("Updated to PSRelay v1.1"). If the update was rolled back, it says so and shows where the log is
- The Advanced drawer shows the installed version next to its title
- Long notices stay on screen longer
- Releases are now published by bumping the version on `main`, not only by pushing a tag

## v1.0

First public build. Built and tested on Windows in CI, but not yet tested with a real PS5. Please report anything that misbehaves.

### Streaming core
- Wraps chiaki-ng: finds it automatically (Program Files, a portable copy next to PSRelay, or PATH) and launches `chiaki stream <nickname> <host> --fullscreen --exit-app-on-stream-exit`
- Writes bitrate (15–50 Mbps), resolution (720p/1080p), FPS (30/60), codec (H.264/HEVC/HEVC HDR) and hardware decoder (D3D11VA by default) into chiaki-ng's settings before each launch, and backs up your original values the first time
- Watchdog restarts the stream after a UDP stall (detected from the receive rate of the network adapter that reaches the console), a frozen stream window or a crash, backing off 1 s, 2 s, 4 s; it never restarts after you quit, and gives up after 3 attempts in 2 minutes
- Runs chiaki-ng at above-normal priority and PSRelay at below-normal while a stream runs
- Optional adapter MTU (e.g. 1450) for the current session, reverted on reboot
- Finds PS5s on your network (UDP 9302) and shows whether each is on or in rest mode
- Measures ping, jitter and packet loss to the console every second (ICMP)

### Interface
- PS5-style screens: console card carousel, Stream tab, Advanced drawer, status bar (ping, controller battery, clock, settings)
- Full controller navigation (D-pad and stick with auto-repeat), Circle = Back and Cross = Confirm everywhere, L1/R1 switch tabs, button prompts on every screen
- On-screen keyboard for IP addresses, PINs, names and paths
- Hold PS for 0.6 s during a stream to open the Control Center: Resume, Reconnect, Bitrate, Quality and Disconnect, plus live telemetry
- Add-console flow accepts messy input, checks the PIN and copies it to the clipboard for chiaki-ng's Register dialog
- Five-step connection progress with clear errors and Try Again
- Ambient background capped at 30 fps; all animation stops and the menu window hides while streaming

### Updates
- Built-in updater: checks GitHub Releases at startup, downloads the new version, verifies its SHA-256 checksum, swaps it in with automatic rollback, and restarts. Settings are kept
- Works with a private repository using a read-only GitHub token, stored encrypted with Windows DPAPI (Advanced → Update access)

### Project
- Tests for the watchdog (fake clock and a real stand-in process), settings writer, input parsing, discovery and controller gestures
- CI on Windows and Linux; tag-driven Windows release builds
- `--dump-chiaki-settings` and `--dry-run` diagnostics
