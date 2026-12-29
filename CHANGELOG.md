<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/07/09 08:00:53.945793
+ Revised: 	2026/12/30 00:45:39.555494
-->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.35.0] - 2026-12-30

### Added
- Renar works in a web browser at renar.app, online since 29 December 2026, with the same screens as the app. You stay signed in until you sign out. Share pictures and copies of your data are downloaded, and the browser's Back button goes back one screen. There is no barcode camera and no in-app updater there
- "Leaked episodes", a setting of the account in Profile › Account, off by default. With it on, an episode that got out before its air date counts as out: it shows on Home and can be marked, by itself or with its season. It needs server 0.38.0, and stays away otherwise
- "Leaked", in a colour of its own and with the official date, on Home's cards, in the episode list and on the episode's page, until that date comes. Shared pictures go by the official date alone
- Two badges with drawings of their own: Time Traveller, for episodes watched before their air date, and Fresh from the Future, for those watched within 24 hours of getting out early

### Changed
- A wide window shows more posters in the Library instead of bigger ones
- renar.app opens Renar instead of the privacy policy. The legal pages keep their addresses

## [0.34.0] - 2026-12-29

### Added
- Badges go through ten levels instead of three: Unranked, Wood, Iron, Bronze, Silver, Gold, Platinum, Emerald, Ruby and Diamond, each with its own rim. It needs server 0.37.0
- A badge with everything its show allows is called complete, as in "Bronze complete" or "Gold complete", and has a tick at its shoulder
- The daily streak has the same levels, from 3 days in a row up. Its rim takes the colours of its level, around the same flame and number
- A badge up close says when its level is the top one for the show
- The level is written under each badge on a profile and on the Badges screen, and beside the badge up close. Badges about a show only told it by the colour of the rim

### Changed
- The Badges screen filters by level instead of by metal: the levels somebody has, the best first, in a row that scrolls sideways when they don't fit
- Badges are ordered by the new levels, a complete one before another of the same level.
- A profile shows the best streak alone among its five badges, as it does with the years
- The streak's card counts towards badges at 3, 7, 14, 30, 60, 100, 200, 365, 730 and 1095 days. They were 7, 30, 100 and every year
- The reason of a Binge from Gold up says the days it took, as in "21 episodes in 3 days"

### Fixed
- The screen for an email's code always has the field for a code that was sent since the app was opened. When the system's secret store refused to keep a note of it, the screen offered to send another one instead

## [0.33.0] - 2026-12-29

### Changed
- Changing the email asks for the password every time, and for the authenticator's code when it is on. It needs server 0.36.0
- The one code goes to the new address, and its screen opens by itself and names it. The first code used to go to the current address without a word about it, so nobody who couldn't read that one could change it
- Correcting an address that was never confirmed asks for the password too

### Fixed
- When somebody else gets the new address before its code is entered, the profile no longer goes on saying that the change is waiting
- Edit profile shows the new address as soon as its code was entered. It kept the old one, ready to be saved again

### Added
- The website's privacy policy, in both languages, says the same as server 0.36.0's, dated 29 December 2026
- renar.app names the certificates that Google Play signs Renar with, so links to a title open the copy installed from Play too

## [0.32.0] - 2026-12-29

### Added
- The checks before every push and release start the Windows app itself against a test server and press everything in it: every save, change, delete and undo, and every screen. They fail when the app closes, when its page reports an error, when a save isn't on the server, or when a new write or screen has no test
- The daily streak has a card at the top of Stats › Activity: the days in a row, the longest run, how far the next badge is, and whether today counts already
- "See the calendar" on that card opens the streak's history a month at a time: a stronger colour for the days with more watched, a flame on those that count, and what was watched on the day pressed. It needs a server that has it, and stays away otherwise
- Before a release is drafted, GitHub's own Windows machine installs the released 0.31.1, the new version over it, and uninstalls it, for one user and for all
- A Badges screen has every badge somebody earned: the last whole year on top, a row for each kind with the best first, and filters by kind and by metal that are remembered
- The badge of a whole year, All year round, for watching something in every one of its months. Its picture is made of the posters of what was watched most that year
- "Share" on a title, an episode or a season opens a sheet with a preview: the poster, the poster over the header picture or no picture; a link to the title's page on Renar, beside the picture and written on it; and the title's name in the app's language, the original one or another. It opens as it was last sent, and the preview keeps its room while the picture is drawn
- A link to a title on renar.app opens the title in Renar on Android, also after signing in first
- A series' page has "Episode grades": every episode's grade in a grid of seasons and episodes, in its colour: the reader's own, Renar's or the metagrades (the mean of Renar's and TMDB's), with a press to open the episode
- An import that is refused because the file has too many titles or comments, or that the server stops because it took too long, says so in the app's language. Too many titles or comments used to read as "That file is too large to import"

### Changed
- The streak on Stats and Activity is the one the badges are given for, as on the profile: it counts the days something was marked as it was watched, and no longer imports or dates typed by hand
- Genres read in the app's language on the pages of films, series and books and in Stats. Those of a book that TMDB doesn't have stay as Open Library wrote them
- Renar looks for a new version two seconds after every start and every hour while it is open, and again 15 minutes after a check that failed. On Windows it waited a minute and then a day; on Android it only looked at the start
- Before signing in, the language is a flag alone in the corner, and its row in Profile has an arrow. The flags are sharp drawings with an edge, instead of small pictures
- A series' grades are shared from the same sheet as the series, as one more picture: the sheet asks whose grades, and the link goes along. The picture numbers the episodes too, and grows for long series so that every grade can be read
- A picture to share is drawn two to four times as fast, and looks the same
- A library of thousands of titles scrolls as smoothly at its end as at its start: the posters are laid out in blocks, and a page that comes no longer lays out all the ones above it
- Upcoming, lists, the feed, someone else's library and the library's names in Explore ask for titles in the app's language, for the servers that can answer in it. Changing the language no longer shows Upcoming's kept lists in the old one
- No text has a long dash in the middle of a sentence any more, in any language, nor do the legal pages, the home page and the text for Google Play
- Galician uses one word for each thing: "filme", "cartel", "valoración", "separador", "app" and "estrea", with "Téntao de novo" after every error. Slips in Spanish, Portuguese and Esperanto are corrected too
- The website's privacy policy and terms, in both languages, say the same as server 0.35.0's, dated 28 December 2026

### Fixed
- The packaging reads who signed an APK in the words of Android's build tools 37 too, which name each signature scheme, and stops when there is more than one signer
- The checks run the tests of the old app and of the Rust app's packaging together again: the script that lists the licences is now `rust/scripts/app_licenses.py`, as its old name hid a module of the old app
- Neighbours no longer touch where a gap was meant: a title's name and its poster on pages without a header picture, "No comments yet" and the box above it, a comment and its author, the paragraphs, headings and lines of About, the notes on the theme screens, and the line under a profile's name. The window tests now fail when one rule of the styles takes away the gap another gives
- A series added in the first moments of its page shows its episodes at once, and a title added that early shows as in the library. The episodes came only when the page was opened again
- The app no longer closes when a button is pressed that has only just become available: saving a new username or e-mail, taking a title out right after adding it in Explore, withdrawing a verification request, following someone, sharing a comment or a series' grades
- A copy built to try the app against a server on the same computer keeps its own folder and session, instead of the installed app's
- On Windows, opening Renar twice brings the open window forward, also when it is open as administrator. Two windows wrote over each other's settings, and the second one stopped an update without a word
- Whoever is signed out can always update on Windows: the notice shows a skipped version too, and the app looks for new ones even with the automatic checks turned off. Without the profile there was no other way to update. Both choices count again after signing in
- Closing the update's notice while signed out hides it until the next start, not for good
- An update that was downloaded whole, but not installed, no longer fails at every later try with "Check your connection"
- An update whose downloaded file was deleted while the app is open can be downloaded again at once, and the app says so. Every press failed with "Couldn't start the installer." until the next check
- A check for updates that only half succeeded keeps the update that is ready. It dropped the offer and deleted the download, and could delete it while the administrator step was reading it
- Cancelling an update stops it at once also while the server says nothing, and a server that takes the request and never answers is given up after a minute
- "Update" on the portable copy leads to the releases' page, as the user guide says, instead of showing an error
- The installer for all users lets only administrators write in Renar's folder when it is outside Program Files. In such a folder anybody on the computer could have changed the program, or the update that runs with administrator rights
- On a Windows without Microsoft Edge WebView2 the installer and the app say that it is missing and offer Microsoft's page. The app closed without a word
- A window that was maximised opens maximised again
- The Windows program has as much room for its work as on other systems, 8 MB instead of 1, and a save takes less of it: a little more would have closed the app
- A Windows release keeps a log, `renar.log` in the app's folder, with its level set by `LOG_LEVEL`. It never grows past 4 MB, and goes on when another program holds it as it gets full
- A crash is written to the log, with where it happened and nothing of the reader's; on Android what it was about no longer reaches the phone's log
- Settings that can't be read for a moment, as when an antivirus holds them, are no longer replaced by empty ones, and damaged ones are kept once as `settings.damaged.json` before new ones take their place
- Settings of the older app that can't be read for a moment are taken over at a later start. They were deleted unread on Android
- The session of the app before 0.31 is tried again on the next two starts when it couldn't be taken over at the first, unless somebody signs in meanwhile. On Android what is left of it is deleted after signing in
- On Android the saved session survives a phone that dies while it is written
- On Android the app's settings, home-made themes included, no longer go to Google's backup
- On Android, choosing a file from an app that doesn't tell its name no longer closes Renar, and a "Save as" that fails no longer deletes an older file that was chosen to be replaced
- "Update and restart", closing the window and signing out wait for what is still being saved: a watch just marked, a setting, pages just tapped on Home, and notes or a page number still in their field. The app ended, or signed out, in the middle of it
- Notes and page numbers typed on a book's page are saved also when Android's back leaves it with the cursor still in the field
- "+" in Explore adds the title also when the app is closed right after pressing it
- "+" in Explore shows only once the app knows what is in the library, and it asks again when it couldn't. Titles that were there already looked as if they weren't
- A setting saved while Home or a settings screen is loading keeps its new value, instead of going back to the old one
- What is set in Home's settings, "Open on Home" changed on another device and having seen the welcome tour count at the next start. It showed the old look and opened on the library
- What is saved of the account goes one at a time, in the order it was asked for. Two settings or two languages changed quickly could end, or look, as the first one left them
- A new profile picture, background, name, address, colour, setting or password, a request to delete the account and turning off the authenticator go through also when their screen or form is closed before the server answers, and a failure is told there too
- "Cancel" on the form of a new password, of deleting the account and of turning off the authenticator answers at once, instead of waiting for the server
- Changing the password no longer signs out the device it was changed on, which happened when something else was loading at that moment, and live updates go on afterwards
- Signing out holds at the next start also when the system refuses at first to delete the saved session
- Saving something of the account no longer holds up the screen for a moment on Windows
- Recovery codes, the first ones too, are shown also when Security was left before they came, and stay there until "I saved them" is pressed. The old codes had stopped working by then, and the new ones were lost
- Going back, or closing the window, while an authenticator that the account must have is being turned on leads to signing in again. It left the account open without its recovery codes ever shown
- An e-mail address corrected while confirming it counts, and "A new code has been sent" is said, also when the dialog is closed before the server answers. The screen went on naming the old address
- Going back while an account is being made, or a code checked, no longer drops the answer: a new account is announced, and what went wrong is said
- On the last day to confirm an e-mail address the app says that less than a day is left, not "1 days", and after it that signing in again needs the confirmation, not "0 days left"
- The welcome tour stays on its step when the server answers for the first time, instead of going back to the first
- Every choice of where something was watched is saved. When the choices were closed before the server had answered, nothing chosen later on that page was
- Rating two watches one after the other in the rating history saves both. The second was lost while the first was being saved
- Two marks or grades given quickly to a title end as the last one, on every screen and on the server. A title removed right after one is removed after it, instead of coming back with an error
- A series that turns out to be still airing can't be added as "Finished" by what was picked before its details came
- Holding down a button that can't be pressed does nothing. An unwatched episode or series opened an empty list of rewatches
- "Save" can't be pressed for a watch's date that is empty or impossible, nor for a review without text. It did nothing, without a word
- A page that can't be loaded again keeps the title's status, dates and buttons beside what went wrong
- The seasons of an open page take the new language's names, and new episodes, without opening the page again
- A long name on the bar of a title's page takes two smaller lines, instead of being cut
- What a screen is still loading stops when the screen is left, in titles, Explore, Upcoming and comments. It went on without its screen, which could close the app
- Dragging the mouse on an episode's page selects text. It opened the next episode or the one before; a finger still does, except in a text field
- Dialogs take the keyboard's focus when they open, keep Tab inside, and give the focus back to where it was when they close
- A dialog on a screen that another one covers no longer answers Escape and Android's back, nor keeps the keyboard's focus, from under it. The card of a new badge waits until the open dialog is closed
- What is done by holding a button down (another rewatch, the list of rewatches, the rating history) can be done with the keyboard, with Shift+Enter or the context-menu key. The rating's button says that it has a history
- Deleting a comment, a list or a title of a list works also while something else is being sent, and "Delete all" notifications can't be pressed while another is being deleted. They did nothing, without a word
- Deleting or opening a notification works also after one has gone from the list while the server was answering
- A pressed notification shows at once that it is being opened, and the last one pressed is the one that opens
- Saving a list closes only the dialog it was sent from, not another one opened meanwhile
- Moving a title of a list while another is being removed keeps the new order, instead of undoing it with an error
- Words typed on in a reply while it is being sent stay
- A new comment or a reply shows also in a discussion of more than a hundred comments
- A page of comments opened with "Load more comments" while the discussion is being refreshed stays. It disappeared, and the button came back
- A like, a dislike or a report stays on screen when it is given while the comments or reviews load again. It disappeared until the next load, though the server had it
- Explore marks what is in the library right when two lists of it arrive in the wrong order
- The average rating is "73" in the ratings too, as in the overview, instead of "73.0", which said a decimal that isn't known
- 360 to 364 days of watching read as 11 months and the rest in days, not as "12mo"
- A window that fills the screen in the first moments of the first start opens like that again
- The mark of who may write reviews reads "Recensionista" in Galician and "Reseñador" in Spanish instead of "Revisor", which is a proofreader; three other Galician texts say "configuración" and "solicitar" as the rest
- The user guide says that a recovery code works only for signing in, and nothing more about a browser version
- A like that another refresh had brought already no longer shows as taken back, with a wrong count
- Pressing "Share" twice on a comment or a review shares it once
- A picture to share has every letter of Esperanto, as in "Finiĝinta", and titles, names and comments in Russian, Greek, Japanese, Korean, Chinese and more, written with the device's own fonts. Each of those letters was an empty box
- An emoji that can't be drawn on a picture to share is left out, without a box or a double space. A title in Arabic, Hebrew, Hindi or Thai goes by its name in the app there, and as it was picked in the words beside the picture
- A Japanese or Chinese text on a picture to share fills its lines and ends in "…" when it is too long. It was cut after one line, without a sign
- Unblocking somebody and leaving at once brings their comments back on every screen, and says it if it failed
- A review half written is there when its dialog is opened again, and so is a theme that wasn't saved. Closing them threw everything away
- An import whose sources had to be asked for with "Try again" shows its progress to the end, instead of stopping at the first step
- An import goes on when its screen is left, and how it ended is told wherever the reader is. Leaving stopped the upload, and a result that came meanwhile was never shown
- While the file of an import is on its way, what other devices change goes on showing
- "Export your data" opened without a connection offers "Try again", which finds a copy that is ready. It offered to ask for another, which the server refuses
- A copy of one's data, an import and any slow answer arrive on a slow connection: only one that goes silent is given up. The whole answer had 15 seconds, and the copy of one's data was fetched three times before it failed
- When the server closes the line of its news right after opening it, the app asks less and less often, and not at the same moment as everybody else's
- A server's address typed as `HTTPS://` keeps the app to https like any other
- A kind of title or a status that only a newer server knows is shown as "Other", instead of leaving the whole library, diary or list empty
- A row of the diary names the platform something was watched on, instead of "Streaming", also when it showed another watch before
- Typing a year in the diary's dates waits for its four digits, instead of jumping to 1900
- A library or a diary scrolled far down no longer loads everything again after a change: only as far as the reader is, and the library only when it is open
- A picture that couldn't be loaded is asked for again when the connection or the reader comes back, instead of staying an icon
- Pictures shown on a device with no room to keep them no longer fill the memory, and a large one no longer stops the app for a moment when it is picked or saved
- "Remove background" can't be pressed while a new picture is being applied
- A theme taken in without a name is called "Untitled theme" in the list, and wherever it is named
- A damaged list of custom themes says that it couldn't be loaded, instead of "No custom themes yet"
- The flame icon's right side is drawn in its place
- Countdowns, ratings, percentages and pressed reactions, which stand on a thin layer of their own colour, read in every theme and in custom ones with a light or a dark colour of their own, and so do the error messages, the bell's number and the "right" line under a field. They had too little contrast in several
- The percentages on Home's large card have a dark ground in light themes, as the rings do, where they could hardly be read
- Grades in Explore and in the diary have solid colours. The see-through ones were hard to read on yellow and orange in dark themes
- On a narrow phone the dialog that places a photo no longer scrolls sideways, and a photo can be placed with the arrow keys, not only by dragging it
- Comments, reviews, notes, titles, names and what is typed in Arabic or Hebrew follow their own direction, with the punctuation on the right side
- A screen reader hears what a button acts on where a list repeats it ("Delete: Quiet ones", "Mark watched: 3. The Quiet Bell"), which of the two fields is the date and which the time, and the name of each colour to pick ("Orange #ff9800")
- A screen reader hears whether "Favorite" and "Show favorites only" are on, which titles are favourites, how far the season and the series are on Home, and how far an update's download is
- Small buttons (a poster's menu, "Add" in Explore, the faces and reactions of comments, the place of a watch, the metals of the badges, the arrows of a list, the circles of colours) are 44 pixels for a finger; only the circles, the arrows and the place of a watch stand a little further apart on a phone
- The ISBN field opens Android's whole keyboard, so an ISBN that ends in X can be typed
- A title opened on a slow connection keeps what is changed while it loads: the heart, the status, the grades and the marks of episodes and seasons went back to what they were, for as long as the page was open
- A series' grades that couldn't be loaded say so in the share sheet, with "Try again", and the others' can still be shared. The sheet waited for them forever
- Marking an episode offers the ones skipped before it also in a series whose seasons don't start at 1 or leave a number out. It complained that it couldn't load seasons that don't exist
- Blocking somebody from a comment takes away their reviews too, and the other way round, on every screen and also when the page was left before the server had answered
- Home and the Library no longer go on offering an episode that was marked when the answer after it was lost
- "Share" on a title, an episode, a season and a series' grades shows that it is working, opens the sheet once however often it is pressed, and not over another screen
- The download of "Export your data" goes on when its screen is left, and how it ended is told wherever the reader is, unless they signed out. Leaving stopped it without a word
- "+10" and "+25" on Home's book card, pressed right after typing a page, go on from the typed page. They went on from the one before, and the typed page was lost
- A series' episodes show also when the app couldn't find out whether it is in the library, instead of loading forever
- "Mark season watched" becomes "Unmark season as watched" once every episode that is out is marked, also in a season still airing, and can't be pressed before the first one is out. It stayed as it was and did nothing
- The diary, notifications, the feed, other people's libraries and a discussion's comments no longer skip rows in the middle when they are loaded again while the next page is on its way, and that page comes without scrolling away and back, in the Library and the lists too
- Marking or deleting a notification no longer hides one that comes at that moment
- The question about marking or unmarking other episodes no longer closes a dialog that was opened meanwhile
- The first Enter on a button after holding it down has opened a dialog works. It did nothing
- On Android, a file of more than about 100 MB can be picked for an import, and one over the limit is refused with a message. Either closed the app
- Months in the Galician watch time are "m", like the other units ("2m 3d"). They were "mes", in the singular
- "In your library" on the book a film or series is based on follows what is added or removed while the page is open
- What was watched, the ratings and the lists of rewatches no longer go back to an older answer when something is changed while they load
- Changing the password asks for the authenticator's code as soon as the authenticator is on. When Security was left before pressing "I saved them", the form had no field for it and the server refused the change
- A session that the server refuses after a right authenticator code is told, and signing in starts again at the password. The button did nothing from then on
- Signing up on another server follows that server's rules, its invite code and its check that it is a person included, and an address changed on one of the two screens counts on the other. The rules of the server before stayed
- A book looked up by its ISBN no longer opens after the panel was closed, nor takes the place of an edition picked meanwhile, from the list or with "Use this edition"
- A discussion whose order couldn't be turned round stays as it was, and so does its button. The button said the other order, and "Load more comments" mixed the two
- A book's editions start again from the first when the app's language has changed, and none is listed twice. The next page came in the order of the other language, with some missing
- A book's page no longer goes back to the language before, nor loses "In your library" on a film or series just added, when two answers come in the wrong order
- A custom theme put on while one of the app's is being saved stays, and a theme picked over a custom one is put on also when Profile was left before the server answered
- Reporting somebody just after following them stays on their profile. It disappeared until the profile was loaded again
- "Like" and "Dislike" of a comment or a review wait for each other, and a like of a reply shows also when the replies were hidden before the server answered. Both pressed quickly could end as either
- "Post" can't be pressed while a comment or a reply is on its way, and what is written meanwhile stays in the box. A second comment wasn't sent, without a word
- A rating given while the comments load shows on the reader's own comments, instead of the one before
- The picture of a comment or a review names the title as the reader sees it, not as it was made
- A very long username on the picture of a comment ends in "…" before the badge and the grade. It was written over them and past the edge
- In Galician, "reconto", "carteis", "cartel", "sobrescribe" and "mantén premido" are written as they should, two questions lost their Spanish opening mark, and the reminder's close button says "Pechar"
- Taking back a like is "Forigi ŝaton" in Esperanto, which had the word for disliking. Galician and Spanish say "Quitar gústame" and "Quitar me gusta", no longer so near to "Non me gusta" and "No me gusta"
- Profile, Third-party licenses, names on Android every library that Gradle packs in the app, 64 with those that CameraX, AppCompat and Material bring, and the libyuv in CameraX with its own license. It named none of them. Packaging the app stops when the list and Gradle differ
- A release can't be built for any server but Renar's own, one on the same computer included, and each finished file is searched for that address before it is signed and before it is published
- An Android release signed with another certificate than the released app's stops by itself. The check had to be asked for
- Publishing a release can be run again after an upload that was cut off, and checks every signature once more before anything is sent
- The checks and the Windows build on GitHub use the Rust version that the project names, the one it is tested with. They took the newest, whose new warnings no pull request could pass
- The development guide publishes the server first, and says which step reaches whom
- The user guide says how a Windows copy updates, which it can do since 0.31.0, and names Profile's rows as the app does
- The design decisions say how the Rust app updates itself on Windows, and why the administrator step checks the installer again
- The home page, not published yet, brings its own fonts instead of asking Google for them, and keeps its sections apart on a phone
- The privacy policy says how long login times, request counts and one-time codes are kept, and what turning on an authenticator does and keeps
- Marking an episode opened from Upcoming or the diary offers the skipped ones from the seasons the series has. In a series that numbers its seasons by the year it asked for two thousand of them, was stopped by the server, and named them all in an error
- A swipe between episodes stays where it is until the season has loaded, and goes on to the next season the series has. It jumped over the rest of a season that hadn't come, and said that there were no more episodes where a number was left out
- A series whose episodes are numbered on from one season to the next opens at the season the reader is at. It opened at the one after it from the first episode watched
- A title that leaves the Library while the next page is on its way no longer hides another one until the Library is loaded again
- What another device changes shows also just after Explore has asked for its ratings. For three seconds it was passed over
- The text of "Try again" and the other softly filled buttons reads in every theme. Under an error it had the grey of the error, too faint in the default theme
- Closing the window on the recovery codes of a new authenticator signs out for certain. The next start could open the account without the codes ever shown
- A window filling a second screen, moved there with the keyboard, opens on that screen again, also when it lay across both before. It went back to the first one
- The bell's number, the place in the ranking and the grades in a series' grid no longer go back to an older answer that comes late
- Percentages in the ranking have a comma in Galician, Spanish, Portuguese and Esperanto ("5,0%"). They had a point
- Swiping from an episode into a season seen before showed its episodes as they were, also after a change of language or a time without a connection
- "Episode grades" loads its grades again when the connection is back, instead of showing the error until "Retry"
- A title's page kept an error in place of the status and the progress after another screen had changed the title
- A file picked on Android and not read, because the app was closed meanwhile, is deleted at the next start instead of at the next pick
- A maximised Windows window that had been more than half over the edge of the screen lost its old place and size
- A theme can't be saved while the digits of its base colour are wrong. It was saved with the colour from before them
- Progress says 100% only when nothing is left: 299 of 300 episodes and 499 of 500 pages say 99%
- Turning the phone while Android asks for the camera ended the barcode scan with "Camera access was refused"

## [0.31.1] - 2026-12-27

### Fixed
- Explore shows films and series as soon as they are there, and adds the books below when they come. It showed nothing until the list of books arrived, which could take 8 seconds

## [0.31.0] - 2026-12-27

Renar is a new program from this version on, written in Rust. It has every screen of the one before, opens several times
faster, and installs over it on Android with the session, the settings and the home-made themes kept. On Windows it is
installed anew, once, and takes them over at its first start.

### Added
- Windows gets an installer in Galician, English, Spanish and both Portugueses, beside the portable zip. An installed copy updates itself: it closes, installs and opens again, and says so when the new version was not installed
- "Português (Portugal)" and "Português (Brasil)", each with every text of its own; someone who already had Portuguese gets the Brazilian one if their device's region is Brazil, until they pick
- A title can be taken out of the library from its page, a book's too, and from the tick on Explore's cards, with the question the library asks
- Explore's cards show how far the reader is in the titles they have
- A series' page says how many episodes are still to air
- Changes made on another device show at once, and what was missed is fetched after a lost connection or sleep
- Android's back gesture asks to press again before it closes the app from a tab
- Screen readers are told which language the app speaks
- On Windows the app remembers its window's size and place
- `rust/` holds the app, and `rust/packaging/` builds, checks, signs and publishes its releases; GitHub builds the Windows files of a tag and checks pull requests
- `renar-sign` is written in Rust too (`rust/crates/tools/sign`), with the same commands, keys and file format
- `rust/scripts/wire.py` writes the types of every request from the server's own description, so a difference stops the build or a test
- `scripts/ci.sh` holds the checks that run before every push to `master`, for both apps; `python` or `rust` checks one side, and `full` is for before a release
- The development guide says how the legal pages on renar.app are published
- The design decisions say why a half-typed comment outlives a rebuilt title screen
- `tests/integration/test_visual_readme.py` and `branding-tools/readme_screenshots.py` take the README's screenshots; the posters they need stay out of the repository

### Changed
- Bars and counts, those in the feed and in other people's libraries too, leave out episodes that haven't aired
- The bar of a series in progress that the reader is up to date with has the colour of a finished one, and the title page says it in words
- The bin on a film's or series' page is beside the status and is named "Remove from library"
- A download of one's data or a theme asks on Android where to put it, instead of opening the share sheet
- The README, the contributing guide and the development guide describe the Rust app: how to install, run, build, sign and release it
- The README's screenshots show Renar on a phone, with both the season and the series in Home's progress rings
- The Python app's tests no longer fail for being slow on a busy computer: Hypothesis's speed checks are off for all of them
- `ruff` is locked at 0.12.3 with the dev tools, so every machine formats and lints with the same version
- The three local plugins of the Python app ask for the Flet it uses (1.1.2 or later) instead of 0.85

### Fixed
- The page of a title that another device removed offers to add it again, instead of an error
- The app says when a title could not be removed from the library, also after its page was left
- Android's bar at the bottom takes the page's colour while the app loads, instead of a black strip
- Android's dark mode no longer repaints a light theme
- Some Galician texts about colours, the countdown and importing were not real Galician
- The Portuguese texts no longer mix European and Brazilian words and two ways of addressing the reader

### Removed
- Old 32-bit Android phones (`armeabi-v7a`) get no new versions: Dioxus, which the app is now built with, doesn't support them. They stay on 0.30.0
- Upcoming no longer has the chips Finished and Dropped, which have nothing to come; a saved filter of either opens as In progress
- Renar is on GitHub and GitLab only: the links and badges to Codeberg are gone, and new versions no longer go there
- The files of 0.22.0, 0.23.0, 0.23.1, 0.24.0 and 0.24.1 are gone from GitHub and GitLab, because they carried the build machine's user folder name; the releases and their notes stay

## [0.30.0] - 2026-12-23

### Added
- `docs/play-store-listing.md` records the content rating answers as submitted, what a closed-test tester does and what Google asks about them
- Your theme follows your account: one picked on a device shows on your others. A theme you built stays on the device you built it on
- Importing a Renar export shows the lists, reviews and pictures it brings back, and how many it couldn't (needs the server update). The privacy policy pages say what an import reads
- The people who test Renar before its release get a sailboat next to their name, "First crew", and a line on their profile that says so (needs the server update). The privacy policy pages explain it
- Badges for watching, with your daily streak, on your profile and on the profiles you can see: On air, Binge, Premiere night, Finale and Daily streak. Tap one for why and when you earned each tier (needs the server update)
- A full-screen card when you earn a silver or gold badge or reach a streak milestone (the screen under it stays as you left it), and a notification for every badge (needs the server update)
- `docs/user-guide.md` explains every screen, with troubleshooting, and `docs/development.md` holds the set-up, builds, release signing and tests

### Changed
- The license is now PBL v2.1; earlier releases stay under v2.0
- The README and CONTRIBUTING name the license version, which closes backlog item B48
- Every list says how long a page it wants, and Upcoming is read in pages, as the server now expects (needs the server update)
- When someone deletes their account, a comment of theirs that others replied to shows as "Deleted comment" and the replies stay, instead of the whole thread disappearing (needs the server update). The Terms and the privacy policy pages say so
- Premium given for life reads "Yours for life" instead of "Active until 01 Jan 9999"
- The README opens with what Renar is, screenshots that follow light and dark mode, the downloads and common questions; the technical detail moved to `docs/`

### Fixed
- A comment or reply being typed is no longer lost when something changes on another device, or someone else comments, and the screen is built again
- A theme picked while the app was asking the server for your settings is no longer undone for a moment by the older answer
- The security scan passes again: the call that starts an authenticator no longer has an empty password as its default
- A package built from a clean checkout ships the same Python it was built with: the Windows build refused itself once a part of the packaging library moved ahead
- The build tooling's tests pass without a `.env`
- The browser tests wait for a screen to settle before they tap on it, so a busy machine no longer fails them, and the light check of the testers' sailboat really runs in light. A new one closes a badge's card over a half-typed comment
- A fresh checkout on Windows keeps the logo files byte for byte

### Security
- Turning on an authenticator in Profile › Security asks for your password first, so someone holding your open session can't lock you out (needs the server update)

## [0.29.1] - 2026-12-22

### Changed
- Android: once an update is downloaded and checked, the update banner and Profile say what to do if Google Play Protect blocks it (More details, then Install anyway)

### Fixed
- An e-mail address with a space the keyboard added after a full stop ("ana. lopez@…") is accepted when signing in, registering or changing it, instead of refused
- Android: the launcher icon follows a switch between light and dark made while Renar is in the background, instead of waiting for the next fresh start
- Android: before you sign in, a cold start after the phone switched between light and dark opens straight in the new look, instead of showing the old one for a moment

## [0.29.0] - 2026-12-21

### Changed
- Where you watched something is two choices, the screen and the platform, set together (Prime Video on the TV), in a tidy grid that stays open; Jellyfin, Emby, Kodi, Pirated, a TV channel, a disc and a file are platforms too, and those of your country come first (needs the server update)
- Explore draws each title as one card: the poster, its name on up to two lines, and the year, the grade and the add button under it
- The barcode camera has a proper screen in the app's own colors: the surroundings are dimmed around a clear window with a moving line, with a light button, a "Type the ISBN" way out, and a short vibration when a book is read
- Explore's pictures are sharp on a phone, and its cards are taller, so posters and covers are no longer cut at the sides

### Fixed
- A service the catalog lists twice shows once in the platform list
- Tapping a platform the catalog lists twice marks it chosen in the grid, and taps made while a save is on its way are never sent twice nor out of order
- While the catalog is down the platform list is asked again at the next opening, instead of staying short for the whole session (needs the server update)
- Long names are no longer cut on a title's banner and top bar, nor drawn over the empty banner's film icon, which now sits at its top
- A platform tapped right after a screen is no longer lost on a phone: a tap restyles the tiles instead of drawing new ones
- A watch's chip names its platform as soon as the title opens, instead of "Streaming" until the choices were opened
- Android: a cold start after the phone switched between light and dark no longer flashes one frame of the other look before the sign-in screen
- Explore shows TMDB's grade again for titles nobody on Renar has rated (needs the server update)
- Android: Renar stays in the recent apps after another app is opened
- Android: the bar at the bottom of the screen takes the theme's color instead of staying black, and the clock and battery are readable over the barcode camera in a light theme
- Closing the barcode camera without scanning leaves Explore as it was; it used to leave the ISBN field open with "That's not a book barcode"
- Explore shows a book's cover whole, whatever its shape, and asks for the large one instead of a 40-pixel picture blown up
- A camera that can't start goes back to the ISBN field with why, instead of leaving a black screen
- The ISBN panel has one close button on a phone, inside the field, instead of a second scan button, and leaves with the Books tab
- The browser tests that add a title from Explore click its add button where the taller cards put it
- The Stats browser test expects the UTC day, the one the web app shows, so it no longer fails between local and UTC midnight

## [0.28.0] - 2026-12-16

### Added

- Explore: Books tab (search, trending, popular) and books in "All"; a book is added from its card
- Book pages with authors, description, status and page progress; books in Library, Home and the feed
- Stats show books read, reading now and pages read; books appear in the diary
- "On screen" on a book's page and "Based on the book" on a film's or series' page; a hint on Home for a book being read
- See and choose a book's edition; page totals follow it
- Type a book's ISBN (Explore's Books tab, or the edition picker) to open or set its exact edition
- Scan a book's barcode on Android (Explore's Books tab, or the edition picker) to open or set its exact edition; a refused camera says why beside the ISBN field (desktop and web type the ISBN)
- Home's card of a book being read has "+10" and "+25" page buttons; the pages are saved once the taps stop
- A finished book offers "Read again", which records a new read
- Windows, Linux and macOS copies check for updates from inside the app (Settings › Updates): the newest release is read from GitHub and GitLab and its portable zip is proven signed before download; a Windows copy then swaps its installed folder and restarts (once a release carries the portable zips; until then the check says there is no build for this system yet)
- The signup says whether a username is free while you type it
- Login asks for your authenticator code when you have one, and an admin without one sets it up first; Profile › Security turns it on and off and makes new recovery codes

### Changed

- About → the story page: the mark's meaning is now the point (you, at birth, and the vessel that keeps your record), the line (a life that thins like a crayon wearing down) and the two rings (the end, with extra time between them, and the Celtic otherworld past them), in every language
- About → the story page: the etymology names the Rhine (Gaulish Rēnos) for ren, the Galician fogar (not the Spanish hogar) for -ar, and a rolled r
- Sign-in and the welcome line say "Your films, shows & books in one place", since books are a full kind
- Profile › Legal names where book data comes from: books, editions and covers from Open Library, and which films and series are based on which books from Wikidata
- The app uses Renar ids for every title: search, Explore, title pages, ratings, comments, reviews, lists and pictures go through Renar's catalog and image routes, and no supplier id reaches the app
- Catalog errors, the refusal of an export from an older Renar and the other new server messages show in Galician, Portuguese, Spanish and Esperanto
- Windows: the app names Breren as its company and keeps its data under Breren; an update moves it there
- Windows, Linux and macOS copies bundle `blake3` for the update check (declared per desktop target in `pyproject.toml`; the Android builds bundle nothing new)
- A desktop restart asked for while the app is saving waits until the app closes, and the banner says so
- Settings › Updates offers to remove an older all-users copy of Renar, through its own uninstaller with administrator rights
- A desktop update that could not be installed is named in the banner (with a link to the releases page) on the next start
- A newer server version starts a desktop update check at once, whatever the automatic setting says
- Slow update downloads (a first byte after 60 s, or under 20 KiB/s) are logged as warnings; the download goes on
- The update helper logs its arguments, its exe and its exit code to `renar-update-helper.log` in the temporary folder
- Windows copies run the update helper in the app's own Python (`python.exe` shipped beside the app), so a desktop update no longer opens a window or depends on the runner's startup
- APKs are named `renar-<version>-<abi>.apk` (with their `.sha1`) as the build writes them, the name the in-app updater checks
- Editing the address on the confirm-email screen asks for your authenticator code too when your account has one (the server now needs it)
- A book's Notes take at most 10,000 characters, the most the server keeps; longer notes it refuses are named as such

### Fixed

- An import that has just ended no longer flashes every stage back to "not started" while the server is finishing it
- Tapping another colour, or another setting, while the last change is still being saved now says "Still saving the last change." instead of "Could not save this setting", since the first save may still go through; a theme picked again before the last pick is saved is refused the same way (reopening the theme picker could send two saves)
- A TV Time import that updated one title says "1 updated" in the singular in Galician, Portuguese, Spanish and Esperanto
- The import summary says "1 entry", "1 follow" and "1 comment" for a single item, not "1 entries" and the like
- Upcoming's month labels say "meses" for several months in Spanish, Portuguese and Galician ("HACE 3 MESES", not "HACE 3 MES"); weeks keep their abbreviation, which fits one or many
- A deleted or blocked comment no longer stays on screen when it sat on a later page of a long thread, and the next page no longer skips a comment
- Posting a comment on a long thread no longer drops the last comment of the first page from the list
- Marking, unmarking or rating an episode or season, a rewatch, a status change, a watch date or place shows on Home and in the stats at once: a second tap no longer marks the same episode again
- Lists and blocked users show every entry, not only the first 60: the lists and blocked users screens load the next page as you scroll to the end, and the add-to-list picker reads every list before it shows them
- Refusals from the server's new checks read as plain sentences instead of "The server returned an error (HTTP n)": an import that is already running, a file too large to import or damaged, a rewatch with nothing to undo, a season on a film or book comment, a title already in the library when relinking, a like, report or block of something deleted meanwhile, an upload the server or a proxy refuses for size or as unavailable, and a comment list that fails to load
- A saved sign-in the server refuses is cleared even when the device's secure storage cannot remove it: the failure is logged and the sign-in screen still shows
- Signing out retries once when the saved sign-in cannot be removed from the device's secure storage, and logs the failure (a token left behind would sign the next start back in)
- The web server loads the shared ban list before it takes its first visitor, so a slow backend no longer stalls that visitor's first request
- A desktop update whose download is redirected to a plain-http address is reported as not downloaded (https is required), not as a failed download with an error log
- A desktop update whose installer stopped before it finished is named as "not installed" at the next start, as the banner promises, even when the installer failed before it could record its outcome
- A non-numeric `RENAR_*` setting for the web server (rate limit, ban length, sync interval) is logged as an error and its default is used, instead of stopping the server at start
- Android: the status bar of the start-up screen and the splash matches the page behind it in light and dark themes, with dark icons on a light theme and pale icons on a dark one (it had been drawn 25% darker than the page)
- Android: a cold start hands over to the first screen without Flutter's default light or dark colour for a frame (the theme is sent in the first page state), and a Midnight start no longer paints the signed-out look first, because its colours stay in the start-up cache (a named accent is cached as the boot screen's grey); one OS-dark Midnight start seen earlier with about a second of that look is not explained yet
- The focused label of a text field, a text button's text (the language picker) and a field's error line take the theme's readable text shade, not the amber or error fill, so they reach 4.5:1 in the light look
- Desktop update: an old copy's folder that Windows could not delete at once (a file still open) stays marked, so the next update clears it instead of failing on every later one
- Desktop update: closing the window or pressing "Update and restart" again while an update is already being installed no longer starts a second install, which could delete the copy being unpacked; the second press no longer closes the window, so a failure of the first is still shown
- Desktop update: an empty staging folder left by an update stopped halfway no longer blocks every later update, and a link in its place is never followed or emptied
- Authenticator setup: the key wraps inside its row, so the copy button stays on screen beside it
- Android: the system splash follows the chosen theme in release builds too; the shrinker had dropped the theme styles, so the splash stayed on the fixed colour
- After a theme switch (built-in, custom, or light/dark following the system) the text on the open screen takes the new theme's text shade at once, instead of keeping the old one until the screen is reopened; scroll position and typed input are kept
- Text reaches 4.5:1 in every theme: amber text and links, labels on amber buttons, error text, accent-yellow text and grey secondary text are darker or lighter shades of their own hue, while backgrounds, accents and surfaces keep their look (Gruvbox light and dark, Solarized, Everforest and Ayu light, Catppuccin latte)
- A premium username colour that could not be read (indigo on the dark cards was about 1.7:1) is lightened or darkened, keeping its hue, until it reads at 4.5:1 on the surface it is drawn on, on every theme, in profiles, feeds, comments, reviews and share cards
- A release signature whose base64 lines are not in their one canonical form (the same bytes with spare bits changed) is refused, so a signature file is accepted only as it was signed
- Notifications not yet read: their title, text and icons use the tint's own ink, so the text is readable on the tint in both looks (the grey and accent they used fell to about 3:1)
- The server's new "The server is busy, please try again" answer shows in Galician, Portuguese, Spanish and Esperanto
- Builds no longer stop on a Flutter lock file left by an older build, and `uv run build --help` builds nothing
- Every screen has its theme's own background, so the start-up screen and the first screen after it match when signed in, and sign in and create account match the rest of the app
- Android 13 and newer: the system splash, the first frame of a cold start, is the chosen theme's background (a custom theme takes the nearest built-in's); Android 12 and older, and the first launch, keep the fixed Gruvbox page colours
- The server's refusals of a username with "@", with invisible characters or with mixed alphabets (Latin with Cyrillic, say) show in Galician, Portuguese, Spanish and Esperanto instead of English
- Windows, Linux and macOS copies: Settings › Updates lines up with the rows around it instead of starting at the card's edge
- A book's "On screen" film or series, and a film's "Based on the book", open that title from the title they came from (the link did nothing), and back returns to it
- Explore's author line under a book is readable in the light look
- A film or series typed by hand (no catalog entry) opens without a "Not found" error from its links
- Android: a signed-in cold start no longer flashes the signed-out Gruvbox colour for a frame: the boot screen can be built a second time before the first screen is up, and that new screen painted the signed-out look until its own preference read ended; it now starts from the look already on show, and a guess never repaints the window; a screen built before its first read ends paints nothing (transparent) until the saved look is read
- A title in a built-in theme with a named accent colour (Midnight's) opens: the title screen crashed reading the name as a hex colour, and the halo check now leaves a named colour unmeasured
- The server's refusals at sign-up (registration closed, the Terms of Service, invite codes, the human check, a taken username or e-mail), of an e-mail confirmation code, of a premium style, of a full list, of an episode not aired yet, of a watch date and of an import of the wrong kind show in Galician, Portuguese, Spanish and Esperanto; a server message the app has no words for shows the general error line instead of English text
- "1 follower" and "deleted in 1 day" read in the singular
- E-mail confirmation: "Send code" stays off for the whole wait after you confirm or resend, and pressing Enter and the button together sends once
- A stats page that could not load says so with "Try again" instead of staying blank, and a missing count shows 0
- Explore: a saved type or feed filter that loads late no longer undoes the one you picked meanwhile
- A title page reloaded while an older load is still running (after a relink, say) shows only the newest
- Going back from sign-in, sign-up or the confirmation screen forgets the typed password; the username stays filled in
- Sign-up: a human check that cannot start offers a retry instead of waiting for ever, and its tick reads on its green badge
- The welcome tour ends on the screen you chose as home, even when that choice loads late
- Custom themes: labels, links, field labels, error lines and text buttons in your own primary or error colour are lightened or darkened until they read at 4.5:1; a built-in accent stored by name (Midnight's yellow) is measured too
- A pasted or imported custom theme code with a malformed colour is refused with the usual message instead of crashing the theme
- The chosen picture in the poster, backdrop and still pickers has a mark that reads on every theme (the amber tick on white was about 1.8:1)
- Profile, import, relink and season status lines, the confirm button of a delete or unmark, and Block take the theme's readable error or yellow shade
- Screens that could not load offer "Try again": a title, an episode, Home, Upcoming, your lists and a list, Ranking (its tabs stay), Premium, Profile, notifications, blocked users and edit profile; an episode that fails no longer blocks the arrows to the next one, and the watch history dialog says it failed instead of spinning
- Home and Upcoming say "Could not refresh the list" when a refresh fails over the list already on screen (Home once, after its quiet retries), the Social feed says why, and one item that can't be drawn no longer leaves the whole screen loading
- Profile no longer flashes an old error before it reloads
- An episode's answer that arrives after you left it no longer opens a question or a message on the screen you went to
- Unmarking seasons that fails says "Could not unmark", not "Could not mark"
- A reaction's count, a watched episode's number, "Search Explore for", a title's status and the percentage on Home's progress chips (a premium colour included) take the theme's readable text shade
- Starting the app without a connection opens your own screens, with "Cannot reach server" shown; the account is refreshed when the server answers
- A refused sign-up field (a password under 8 characters, a username too short or long, an e-mail address that isn't one) is named in your language instead of the server's English
- A rating typed as 0, as more than 100 or left blank is saved as 1 or 100, or refused with a message, in the rating dialog and in a review, instead of saving a different number than the field shows
- Rating chips pick the right look when the theme follows the system
- A reaction dims while it is being sent; a double tap on "watch next", a theme, a language or a report sends once
- Opening a notification no longer freezes the screen while the list reloads
- Ranking and Social tabs switched quickly no longer show another tab's results, and a Social search shows that it is loading
- A missing show name is left blank instead of "?"; the average rating shows one decimal; the etymology line on About Renar is translated
- The web version's abuse guard works behind a proxy: a visitor behind a Cloudflare Tunnel or a reverse proxy is counted, and can be banned, instead of the proxy itself (`RENAR_TRUSTED_PROXIES` names a proxy on another machine)
- Old update downloads are removed: after each successful update check the zips or APKs of older releases go, the newest one stays, so they no longer pile up in the app's folder
- A double tap on rewatch, favourite, a status, "Add" in Explore, a book's "Read again", "Use this edition", "Add to library" or "Mark as read" sends once; Enter then leaving a book's rating or page field saves once
- Episode label and Home progress styles picked quickly in a row end on the last one picked, and a refused colour goes back to the last one the server kept
- A book page, a title's episodes or season, comments, reviews, Explore, an edition list and the style screens that could not load offer "Try again"; the "on screen" row and a book card's hint stay quiet instead
- The gap offer after marking an episode no longer opens on a screen you went to meanwhile, nor do date, place, Explore, Home and Upcoming messages
- A book's quick pages field shows the old value again when saving it fails
- Sharing a season whose episodes could not load says so instead of making a card with the wrong dates
- The built-in theme names on Profile (Gruvbox hard, Solarized dark, Ayu light…) say "light", "dark" and "hard" in your language
- The Home progress style names (Rings, Capsule bar, Percent chips) show in Galician, Portuguese, Spanish and Esperanto on Profile and on their own screen
- Posters and share-card images are fetched with the same certificates as the rest of the app, loaded on first use instead of at start-up
- Home progress style: a colour picked while a style is being saved is no longer dropped or sent out of order, and a failed colour save puts back the colour the server holds on the picker you are looking at
- A page number, rating or ISBN typed with a superscript or other non-ASCII digit (such as "²") is refused with the usual message instead of failing silently
- A download whose Content-Length header carries such a character is treated as having no announced size, instead of failing
- An offline start after a save of your profile or e-mail shows the saved details, not the ones from before the save
- Update checks that overlap (the automatic one, a server change, and "Check now") keep the newest answer, and a failed check keeps an update already found on offer
- A desktop update download in progress is never deleted by the cleanup of older downloads, and a download started meanwhile keeps its partial file
- Cancelling a desktop update download no longer freezes the window for up to two seconds
- A malformed forwarded address from a trusted proxy no longer exempts its visitors from the abuse guard: they are counted together under one key, and the log says so once
- A desktop update removes only the leftover folders it made; a folder of the same name it did not make is left in place and the log says why
- A desktop update download that would unpack to more than 2 GiB is refused before anything is written beyond the limit
- Title screen: the toasts for a season's episodes or watch history failing to load, a finished season, a removed rating and a failed share no longer appear over another screen once you have left the title
- An older all-users copy whose uninstaller is already gone is logged as missing, with its whole command, instead of as a program "outside its folder" (the wrong name "C:\Program" was logged); an unquoted one is not offered, a quoted one is offered with a warning
- Builds: `--tg` and `--publish` send this version's own APKs (`renar-<version>-<abi>.apk`) and stop when one is missing, instead of sending an older build's APK left in `build/apk`; `--tg` needs `--split`
- A blank `RENAR_FRONTEND_PORT` starts the app on the default port (8550), as the other settings treat a blank value, instead of failing to start
- Desktop: each step of a window close (saving the window position, releasing the session, stopping the updaters) runs even when an earlier one fails, and each failure is logged
- Android: a system splash style the system did not take is sent again on the next theme change, instead of never
- The default launcher icon's background is the dark theme's background (`#282828`), one value in the build settings
- A failed barcode scan is logged once, not twice
- A colour picked for a status or a countdown is shown as saved only once the server has it; a failed save puts back the last saved colour, and a pick made while another one is saving is held back
- A settings switch is held back while its change is still saving, and a failed change puts it back on the saved setting
- Notifications no longer bring back the rows you just marked read or deleted when an older load of the list finishes late
- The feed and the lists no longer show an older answer over a newer one when the answers arrive out of order
- Saving a custom theme twice in a row makes one theme, not two
- A second background picked while one is being applied is held back instead of being sent on top of it
- Windows: an update no longer stays blocked for good after an old folder could only be partly removed (a file still in use); the next update works, and the leftover is cleaned up later
- An update that is cancelled or fails while it downloads is offered again at once, instead of waiting for the next successful check
- A slow update check that finishes after a newer check which failed is no longer thrown away: its answer is shown
- Typing or scanning a book's ISBN opens that book; it used to show "Something went wrong" instead
- Stats: the label of a ranking is translated into your language, as on the Ranking screen
- Stats: the medals of the top three shows are readable in light and dark themes
- Diary and Library: changing a filter quickly no longer leaves "End of the list" or "Loading more…" under the spinner
- Custom themes: a load that fails shows the error with "Try again" instead of a spinner that never stops
- Custom themes: deleting the applied theme always removes it from the list, and says so if switching back to the previous theme fails
- Custom themes: a second tap on Import makes one theme and shows one message
- Explore: a search that fires after you have left Explore no longer runs there
- Library and Social: a failed refresh shows no error message once you have left the screen
- Desktop update: when the new copy cannot be put in place, moving the old copy back is retried for a minute; if it still cannot be moved back, the app starts from the old copy's folder and the log names both folders
- Desktop update: a pre-release such as 0.29.0-rc1 keeps its suffix in the install record and the "not installed" notice, instead of being shown as 0.29.0
- Desktop update: after a failed check while an update is offered, the next automatic check comes after an hour, as documented, instead of a day
- Desktop update: the leftover folders of earlier updates are also removed at each start of the app (after 40 minutes); a folder that needs administrator rights is left to the next update that runs elevated
- Sign-in at start: a server error (500, or 502, 503 or 504 from a proxy) is treated like an unreachable server: the app starts from the account kept on this device, or shows "Cannot reach server" and keeps you signed in
- Web version: only 0, false, no or off turn the abuse guard off; a blank RENAR_ABUSE_GUARD_ENABLED keeps it on, as an unset one does, and a mistyped value keeps it on with a warning instead of turning it off
- Typing or scanning an ISBN opens its book only while you are still on the screen you looked it up from, and only the newest lookup counts: an older one that answers late no longer takes you to a different book
- Choosing an edition twice in quick succession sends both choices in order and shows the one you chose last, not whichever answer came back first; a failed choice says so
- Home's progress style: when saving a style fails, the preview, the highlight and the default dot go back to the style that is saved, instead of keeping the one that did not save
- After a watch date, a new watch or a rating history change, a failed refresh of an episode's badges, date or community average now says so while you are still on that episode
- Desktop update: the downloaded update is checked and unpacked from the same bytes, so a file swapped in the download folder after the check can no longer be installed (an all-users install does that step as administrator); an update over 200 MiB is refused
- Publishing an Android build: the admin token and the Cloudflare Access secret are sent only over https; the publish without a rebuild also takes plain http to this computer (127.0.0.1, ::1 or localhost); any other address is refused before anything is sent
- Blocking a user from their profile goes back to the previous screen as it should; it could leave you stuck on the blocked profile
- Explore: changing the tab or the search while results are still loading no longer stores the new tab's results under the old tab's name
- A link from a title's source, a library entry or a notification opens only if it is a web address (http or https); any other kind is refused with "Something went wrong" instead of being handed to the system
- Home: when two refreshes overlap (a watched tap, a retry, "Try again"), the older answer no longer replaces the newer list or shows its error
- Home's progress style: after a reload that found a style or colour changed on another device, a failed save goes back to the value the account now holds, not the one from when the page was first opened
- Authenticator set-up: when signing in fails after the recovery codes are shown, "I saved them" can be tapped again instead of staying greyed out
- A book's Notes you are typing are no longer lost when a rating or page save refreshes the page; they are kept until saved
- An unaired episode's yellow line over a still is readable on light themes
- Signing out removes the address the last confirmation code was sent to, and that address is kept in the device's secure storage instead of plain preferences
- A damaged or unreadable saved confirmation-code record no longer keeps the app on the splash screen at start-up
- Book page: a failed load or a failed Notes save no longer leaves the page on its spinner; Try again shows the page, and the typed Notes stay in the field after a failed save
- Sign-in code: an address an older build left in plain preferences is removed at start
- Sign-in code: a used or voided code forgets the stored address even when this run did not send it
- Sign-out: a save of the stored code still on its way can no longer write the address back after the sign-out
- Premium: a second background picture chosen while one is still being applied is refused with "An image is still being applied." instead of being dropped silently
- Comments: on a thread with more than 100 top-level comments, posting or deleting one no longer makes "Load more comments" skip a comment
- Profile › Security: one recovery code left reads "1 recovery code left", not "1 recovery codes left"
- Search: after following someone with the search box cleared, the button shows "Unfollow" and a second tap unfollows instead of following again
- Export: tapping Download twice starts one download and one save dialog
- Profile: text typed while a field is saved, and a comment typed while it is sent, is kept when the save or send finishes
- Book page: a Notes save that fails keeps your text in the field with the error shown, and later rating, status or reload changes still show the page; a failed reload keeps the typed Notes for the retry
- Home: the season ring counts the episodes before the next one as watched, so a fresh season starts at 0% and 4 of 10 shows 40%
- Home: titles follow the app language and the "Show original titles" setting, in the rows and on book cards
- Library: a search with surrounding spaces finds the same as without them, and a search of only spaces is no search
- Stats: a ranking with only one user no longer reads "bottom 100.0%"
- Books: a page count of your own of one page reads "1 page (your count)", not "1 pages"
- Profiles and people rows: each count agrees with its own number ("1 gardado", "1 seguidor · 3 seguindo"), and Galician and Spanish say "seguindo"/"siguiendo" for one follower as for many
- Notifications: a new-episode notification reads in your language ("Novo episodio: …", "emitido o …"), not in the server's English
- Books: a page typed while the last page was still saving is kept and saved next, instead of being overwritten by the saved page
- One rating and one episode read in the singular: "1 rating" on rating badges, "1 ep" and "1/1 ep" on the feed and profiles, and on Stats' Activity row
- Comments: a page loaded with "Load more" that lands after the thread was reloaded (a delete, a post or a new sort) is dropped, so a deleted comment no longer comes back
- Stats: a viewer whose account is not confirmed yet no longer reads "bottom 0.0%"; the rank stops at the last place, also on Stats and the Ranking screen ("#100 of 100", not "#101 of 100")
- Stats: "top" and "bottom" standings are translated in Galician, Portuguese and Spanish
- Home: a poster or backdrop you set or clear shows at once, not the old one kept in the cache
- A season of one episode, a book of one page and the "1 more tap" countdown read in the singular in every language

## [0.27.5] - 2026-12-09

### Fixed

- A saved theme filter or comments or reviews tab that loads late no longer undoes a choice made before it arrived
- The theme picker's filter and a title's comments or reviews tab are remembered for each account, not shared by everyone on the device
- A profile whose account is suspended while you scroll its library or press Follow ends on the calm notice instead of a retry or an error
- Images, share cards, the update check and download, the live-update connection and the anti-abuse calls refuse a plain-http address in a built copy, as the API already did
- The window's size and position are saved once a move or resize has settled, and written again when the window closes
- A profile of a suspended account shows a calm "This account is suspended" notice instead of an error
- The desktop window opens at the size and position you last left it, if they still fit on screen
- A title page opens on the comments or reviews tab you last chose
- The theme picker remembers the light or dark filter you last chose
- Bundled logos and badges are read once rather than on every screen build
- An update whose download link is neither an https address nor a path from the backend's root is not offered
- A failed update check or a too-large update notice keeps the Profile version and build line, with the notice under it
- The anti-abuse guard's shared secret goes over plain http only from a source checkout, to a backend on this computer or the local network (with a one-time warning); a built copy sends it over https only
- A download that is trickling in slowly stops at its 30-minute limit or on cancel, without waiting for a full 64 KB
- An API request that the server redirects to a plain `http://` address is refused in a built copy, so a password or token is never sent in the clear
- Copying a share card to the clipboard reads the card off the screen's thread, so the app doesn't pause while it does
- A plain-http server address saved by an older version is removed at start, with a notice, instead of being ignored every time without a word
- An update larger than 200 MB is not downloaded: the Profile line says so, and the download message names the limit
- An update that doesn't match its checksum or size, and one that isn't signed by Renar's release key, each say which in their own message, instead of both saying the download was damaged
- A failed update check says so on the Profile app version line when no update is known, instead of failing silently, and Profile doesn't ask the server again for 10 minutes after a failed check
- An update download that fails on the network keeps what it has downloaded, so the next Update continues from there instead of starting over
- An update whose download link isn't https is not offered, and a download never follows a redirect to a plain `http://` address
- An update download still running after 30 minutes stops with a message saying so, and continues where it stopped on the next Update
- Every build, desktop, iOS and web included, refuses to be made against a plain `http://` backend address, and a built copy refuses a plain-http address baked into it or set in `RENAR_API_URL`, so no installed copy can send a password in the clear
- The TV Time and Renar import summary shows its episode, comment, match and rewatch counts in your language, not in English
- An update download stopped by closing the app (or by Android) continues where it stopped the next time you tap Update, instead of starting again from zero
- The Android app no longer allows unencrypted (plain http) connections at all: it only ever talks to an https server
- A file over 200 MB (the most the server takes) is refused with a message as soon as you pick it, instead of being loaded whole first, which could make the app run out of memory
- The app's debug log no longer keeps the text of a server error page, which could repeat what you had typed
- Every installed copy (APK, Play, Windows, Linux, macOS and web builds) refuses a plain `http://` server address and ignores one saved by an older version, so your password is never sent unencrypted; only a source checkout still takes one
- A source checkout no longer keeps the backend address and channel of the last build: `uv run build` removes both stamps when it ends, so `uv run app` never talks to prod by accident; a flag's value (such as the icon colour) is never taken for the build target
- Share cards made in the web app (or wherever the app's cache folder can't be found) go to the app's own storage, or a private folder removed when the app quits, instead of a system temp folder every user of the machine shares
- The server's error messages (a taken username, a wrong password, a title already in a list and 70 more) show in Galician, Portuguese, Spanish and Esperanto instead of English
- The web app's file uploads keep working when `FLET_SECRET_KEY` is left blank in `.env`: a blank value counts as none and a random key is used

## [0.27.4] - 2026-12-08

### Changed

- `uv run ruff check` enforces the clean-code limits (complexity, statements, branches, locals, nesting, returns) with renar-backend's settings, and `tests/test_code_limits.py` the rest (4 parameters, 40-line functions, 500-line files, a reason on every `noqa`); every function over them is marked with the BACKLOG item that splits it, and a new one over them fails
- The share-card drawing code is split into named steps within the limits (a layout helper per row, the pill and cover steps shared), every card image unchanged

## [0.27.3] - 2026-12-05

### Fixed

- Android: the boot screen has the look of the screen that follows it; with no theme picked it used to flash the dark default before a light sign-in screen

## [0.27.2] - 2026-12-02

### Fixed

- Android: the app opens again (0.27.1 stopped at start with "No module named 'renar_frontend'", so 0.27.1 has no release)

## [0.27.1] - 2026-12-02

### Fixed

- Android: the app builds with Renar's boot screen (0.27.0's build stopped on a file the build deleted, so 0.27.0 has no release)

## [0.27.0] - 2026-12-02

### Added

- See and change when you watched something
- Say where you watched something

### Changed

- App updates are installed only when they carry the project's release signature
- Older comments, notifications, feed entries and profile titles load as you scroll
- The app starts without waiting for the HTTPS certificates to load
- The library keeps loading when the server gives smaller pages than asked for
- A notice about new legal texts shows a gavel and opens the Terms when tapped
- Updated the libraries the app is built on (httpx 0.29, uvicorn 0.55, cryptography 51)

### Fixed

- Stats and the diary follow your local time
- Web: the server no longer keeps memory of visitors who left
- Android: the start-up screen shows Renar's look again (Flet 1.1's named boot screen replaces the build-time patches)
- Web: a closed browser tab releases its connections, cached results and events stream at once; a closed desktop window cancels a running update download
- Web: a closed browser tab's session is released after 5 minutes instead of an hour (`FLET_SESSION_TIMEOUT` overrides it)
- Web: an error in one visitor's connection no longer pauses the app for the others
- Android builds carry a build number that rises with every version
- Web: an empty `FLET_SESSION_TIMEOUT` in `.env` keeps the 5-minute default; `.env.example` now lists it

## [0.26.0] - 2026-11-28

### Added

- A confirmation before deleting comments, reviews, lists, all notifications
  or a rewatch, and before unmarking a whole season or show
- Loading and error states with "Try again" in import sources, episodes,
  Explore and the people you follow
- Tooltips on icon-only buttons, the back arrow and color swatches, in every
  language
- A size limit for uploads on the web version (`FLET_MAX_UPLOAD_SIZE`)

### Changed

- Dates are written out in the app's language and in local time; weekdays,
  units and large numbers follow the language too
- Relinking a title searches in the app's language
- Posters show their icon until the image arrives
- The image cache is capped at 200 MB and only keeps images; old share cards
  are deleted
- `--publish` refuses `--arch` and an unreadable version, and a signed Android
  build stops if it would come out debug-signed
- The landing page describes films and shows only, with 1-100 ratings

### Removed

- 92 translations nothing used

### Fixed

- On Android, leaving the app with the back button and opening it again showed
  a Home screen that never finished loading
- On Android, opening the app again after Android had closed it in the
  background showed a Home screen that never finished loading
- On Android, back closed the app at once instead of asking for a second press
- On Android, back from Home opened Library when the app had started already
  signed in
- Posters that had loaded turned into icons after 15 seconds
- "Next episode watched" from Home or Library left no watch behind, and could
  finish a show that is still airing
- A mistyped current password signed you out
- The code screen didn't take a code sent from another screen or an earlier
  run, and Edit profile showed an old address while a change waited for its
  codes
- On the web version, a browser that left while it was being sent something,
  or before it finished connecting, kept its session in memory for good
- Sign-up could not be retried after a failure, and the human check never
  recovered from an error or a timeout
- Marking or rating an episode and then swiping changed the next one
- Late answers replaced newer seasons, filters or searches, and Upcoming's
  history skipped or repeated rows
- After signing out, a late answer could show one account's data to the next
  one or sign it out, and live updates kept the previous account's connection
- A failed read of the saved custom themes could erase all of them
- Rewatch and rating history froze the app while they loaded
- A grade typed and saved without leaving the field was not the one saved
- An update could be installed as the wrong version, stay stuck downloading,
  or be deleted by starting offline
- A double tap could send an action twice
- The export status spun forever before the first export
- Rankings with several metrics crashed
- Hex color and name errors, import stages and the library's empty state never
  showed
- Lists skipped items after a removal, ended after a failed page, lost quick
  reorderings, and long list dialogs didn't scroll
- Emptying a profile field said "Saved" without saving, and a new photo
  discarded unsaved text
- A like rebuilt the comments and lost a half-typed reply
- Portrait photos were framed wrong in the position picker
- White, black, grey and near-black or near-white custom colors, and the
  notices of themes that use them, could not be read on some backgrounds
- The splash kept the previous theme's colors
- Phone browsers started on a blank screen
- Quitting could hang on a list still filling
- Failed status and language changes, and several other errors, were silent
- "1 seasons" and "1 episodes"

### Security

- Web uploads could read or delete other files of the server, or reach another
  visitor
- Web visitors could point the server at another address
- Build logs printed the Telegram bot token and the admin path
- A ban report the backend refuses no longer counts as sent, and one flood
  counts as one strike

## [0.25.2] - 2026-11-24

### Fixed

- On Android the app closed itself a few seconds after its first start on a
  device in light mode, and whenever the device switched between light and
  dark while the app was open
- Switching the device between light and dark with the app open replaced it
  with an error page (since 0.25.0); the sign-in screens now follow the switch

## [0.25.1] - 2026-11-24

### Fixed

- On Android the first visit to a screen could still freeze the app:
  the controls loaded in advance were never loaded there
- The web version could lock up for good in Chrome and Edge: it is now drawn
  with CanvasKit, the engine other browsers already used
- An app closed in the middle of saving the loading screen's colours no
  longer loses them

## [0.25.0] - 2026-11-23

### Added

- Sign-up asks you to confirm you're 14 or older and accept the Terms and
  Privacy Policy: one checkbox with links to both pages, and Register
  stays disabled until it is ticked
- The Terms of Service and the privacy policy are available in Spanish at
  renar.app/es/terms/ and /es/privacy/; the app opens them when its
  language is Spanish
- The sign-in, sign-up and e-mail confirmation screens follow your device's
  light or dark setting until you pick a theme: Gruvbox light on a light
  device, Gruvbox soft on a dark one

### Changed

- The Terms of Service and the privacy policy say who runs Renar (Breren), that
  notes and personal links are visible only to you, and give 30 days for
  server logs
- The "new version available" notice at the bottom stays until you close
  it with ✕. Its Update button downloads the update right there and shows
  the progress, as Profile → App version does, then opens the installer

### Fixed

- On a light system the loading screen no longer turns dark before the
  sign-in screen. On the web it no longer starts in the colours of whoever
  opened the app last
- Opening a screen for the first time no longer freezes the app while its
  controls load, and a busy disk no longer does when the theme is applied

### Security

- Removed leaked LAN addresses from the repository history. The server
  address hint on the sign-in screen now reads `http://192.168.0.50:8000`

## [0.24.1] - 2026-11-16

### Fixed

- The Android app crashes at start in 0.24.0 (`AssertionError` in
  `find_dotenv`); it now starts. The `.env` lookup no longer depends on the
  build machine's source paths

## [0.24.0] - 2026-11-16

### Added

- Block other users from their profile, comments or reviews, and unblock
  them from Profile → Blocked users
- Reviews and profiles can be reported, like comments
- Importing a Renar export shows how many blocks were restored
- Profile → Legal → Terms of Service opens the terms at renar.app/terms
  (the page itself goes live with the next site deploy)
- `--publish` sends a Cloudflare Access service token when one is stored
  for the target host
- Profile → Legal → Privacy Policy now opens the published policy at
  renar.app/privacy
- Diary (Stats → Diary): everything you have watched, newest first and
  grouped by day, with filters by type and date range
- Reviews can be liked, disliked and shared as an image
- Comments can be listed newest or oldest first; the choice is remembered
- A season can be graded once all its aired episodes are watched; the
  season share card shows the grade
- Share a show's episode grade grid as one image, from your own grades,
  the Renar average or the TMDB average
- Profile option to show your own rating on share cards in place of the
  community average
- Premium: choose how many items the Library loads at a time (30 to 240)

### Changed

- Built on Flet 1.1 (was 0.85), with every other dependency brought up
  to date. Themes keep their tinted backgrounds and cards
- Genre tags in Stats and the unmatched titles of an import are plain
  filled labels (they looked greyed out, like disabled buttons)

### Fixed

- `uv run build apk` accepts Flet 1.1's APK layout, where the bundled
  Python packages live in `assets/sitepackages.zip`; it rejected every
  good build as missing them
- Dates show the month in the app's language (they were always in English)
- A diary date range that crosses a daylight-saving clock change no
  longer misses or adds an hour at its end
- A failed share image or upload shows a plain message in the app's
  language; the technical error text now only goes to the log
- An import upload that can't be read back reports it instead of doing
  nothing
- The app no longer stalls after an action or while scrolling a long
  list, mostly seen on Android with a large library:
  - scrolling and tapping no longer re-check every tile on the screen
  - favoriting, changing the status or marking the next episode in the
    Library updates that one tile and keeps your place in the list
  - a change you make yourself no longer reloads the screen a second
    time when the server confirms it
  - the Library and Explore build the tiles a screen needs, not three to
    four times as many
  - opening a screen for the first time no longer pauses the app while
    it loads
  - checking an episode or scrolling a title no longer re-checks every
    episode row of the season
  - a long season shows its first episodes at once and the rest right
    after, instead of pausing until all of them are ready
  - lists fill in smaller steps, so taps get through while they load
  - writing an error to the log no longer pauses the app
- The app now logs whenever its interface is held up for a quarter of a
  second or more, with what it was doing, and the test suite fails if that
  goes over a set limit

## [0.23.1] - 2026-11-11

### Fixed

- Browsing quickly no longer freezes or crashes the app, mostly seen on
  Android. Screens that finished loading while you were already tapping
  elsewhere could jam the app, so taps stopped working and screens stayed
  half drawn.

## [0.23.0] - 2026-11-10

### Changed

- The Android package name is now `app.renar` (was
  `com.breren.renar_frontend`), ahead of the Google Play listing. An install
  of an older build is a separate app: uninstall it and install the new one.

## [0.22.0] - 2026-11-10

### Added

- In-app update on Android: a sideloaded install says when a new version is
  out, and Profile → App version → Update downloads it, checks it and opens
  Android's install screen. Play Store builds never update themselves.

- `uv run build apk --split --publish [notes]` uploads the three per-ABI APKs
  to the backend the build points at, for in-app updates, using that
  backend's admin API token and admin path from the OS keyring (see README
  "Build"). Every build now records its channel (`apk`, `aab`, …) so the
  app knows whether it may update itself.

### Changed

- Home, Upcoming, Profile and Premium load faster: each screen now sends its
  requests together instead of waiting for your account details first,
  saving one round trip to the server per visit.
- A server that can't be reached now fails within 5 seconds instead of 15,
  and a pending Home retry no longer keeps the app open after you quit.

- Shows still airing no longer show as "Caught up". An airing show you're
  up to date on stays "In progress", so it keeps appearing under the
  Upcoming tab's "In progress" filter. "Finished" is no longer offered for
  an airing show in the status dropdown or the library tile menu. The
  custom-theme builder's teal swatch is now labelled "Recent activity",
  after the stats card it colours.

- The backlog moved from `docs/backlog.md` to a root `TODO.md`, with every
  item tagged `[Blocking for 1.0]` or `[Future]`; references in the code,
  `CONTRIBUTING.md`, and `README.md` now point at it.

### Security

- Upgraded anyio, certifi, filelock, httpcore2, httpx2, msgpack, oauthlib,
  pillow and urllib3 past their published vulnerabilities

## [0.21.4] - 2026-09-30

### Fixed

- Swiping past the first or last episode of a show left the episode
  screen stuck on its loading spinner forever instead of restoring the
  episode that was already showing.
- Home could get stuck on its loading spinner forever if the initial
  load failed and its retry backoff (2s/5s/10s) also failed with nothing
  cached to fall back on — it now shows a "Cannot reach server" error
  state instead.
- `list_custom_themes()` could raise on corrupted locally-stored theme
  data, silently killing an awaiting caller's coroutine and leaving its
  screen stuck on its loading spinner.
- A poster whose fetch stalled or never resolved stayed blank
  indefinitely on Home, Upcoming, and Library — `poster_image()` now
  falls back to its placeholder icon after 15s when the fetch hasn't
  resolved.

## [0.21.3] - 2026-09-23

### Fixed

- 16 views used a raw `page.navigate(route)` lambda as the AppBar back button
  instead of `back_button(page, fallback=route)`, causing the view stack to
  grow unboundedly on repeated back-navigations. All affected views now use
  `back_button`: `episode_label_style_view`, `home_progress_style_view`,
  `premium_view`, `appearance_colors_view`, `custom_theme_builder_view`,
  `custom_themes_view`, `edit_profile_view`, `export_data_view`,
  `import_view`, `notifications_view`, `social_view`, `ranking_view`,
  `stats_activity_view`, `stats_genres_view`, `stats_ratings_view`,
  `stats_shows_view`.
- File headers (Created/Revised metadata) were missing on five Stats
  drill-down views added in 0.21.x: `ranking_view.py`,
  `stats_activity_view.py`, `stats_genres_view.py`, `stats_ratings_view.py`,
  `stats_shows_view.py`. Headers added.
- Seven test helpers that constructed views with the old hard-coded back
  `page.navigate` were updated to match the new `back_button` pattern so the
  test suite remained green after the navigation fix.

## [0.21.2] - 2026-09-07

### Added

- E2E coverage for every previously-untested feature: episode watch/rewatch,
  notifications, Upcoming's countdown tiers, all four Stats drill-downs,
  Premium's color pickers/verification/custom poster-backdrop-episode-still
  pickers, Export, Import, and language switching (`test_e2e_*.py`). Every
  frontend-owned feature now has at least one real browser click-through test.
- `test_contract.py` grown from ~20 to 55/87 documented endpoints validated
  against real response bodies, including a new `_tmdb` batch against
  `live_backend_with_tmdb` and `POST /media/reviews` (unlocked by a new
  `_itest/whitelist_reviewer` seeding endpoint in renar-backend).
- Two new visual regression baselines: `light_theme_library_screen` (the
  premium-gated "Gruvbox light" theme) and `premium_style_screen` (custom
  ring/username colors).

### Fixed

- `serve_web.py` passed `upload_dir`/`assets_dir` to `ft.run(...)` as bare
  relative strings, resolved against the process's cwd instead of the
  package directory — any invocation with a different cwd (including the
  new integration test suite's own `web.exe` launch) silently uploaded files
  to the wrong directory, breaking Import, Premium background images, and
  avatar uploads with an unhandled `FileNotFoundError`. Both paths are now
  absolute, built from the same base directory `views/ui.py`'s `UPLOAD_DIR`
  already used.

## [0.21.1] - 2026-09-04

### Changed

- `ranking_view.py`'s `render_ranking()` dropped the dead `r is None`
  branch — its only caller crashes on `r["metrics"]` before ever passing
  `None`, so the guard and its `xfail`-marked dead-code test were unreachable.
- `rewatch_widget._format_watched_at()` renamed to public `format_watched_at()`
  and reused from `rating_history_dialog.py`, replacing a byte-for-byte
  duplicate `_format_watched_at()` that existed only because the original was
  private.
- Test `run_task` fakes across `test_custom_theme_builder_view.py`,
  `test_custom_themes_view.py`, `test_library_view.py`, and
  `test_profile_view.py` now close the coroutine on `RuntimeError` instead of
  `contextlib.suppress`-ing it silently, avoiding an unclosed-coroutine
  `RuntimeWarning` when `asyncio.run()` fails because a loop is already
  running.

## [0.21.0] - 2026-09-03

### Added

- `landing/`: static HTML/CSS marketing landing page for `renar.app` (hero,
  feature grid, illustrative UI showcase, Premium teaser, footer), no build
  step, matching the app's Gruvbox-dark branding. Verified responsive at
  desktop and phone widths. Not deployed yet — see `docs/backlog.md`.
- E2E journey coverage: comments post/delete/like/reply
  (`test_e2e_comments.py`), profile editing (`test_e2e_profile.py`),
  password change + account deletion grace period (`test_e2e_account.py`),
  and social follow/search/feed/unfollow across two accounts
  (`test_e2e_social.py`).
- 26 new property tests covering `media_labels`' status/season-run/show
  facts, i18n's translation-fallback behavior, and `image_meta`'s PNG/JPEG/
  WebP header round-trips.
- Visual regression baselines (2% pixel-diff tolerance) for Library, Title,
  Profile, and Stats, seeded with deterministic offline data.

### Changed

- `test_contract.py` now validates real response bodies against the
  backend's declared `response_model` schemas (`jsonschema` added as a dev
  dependency), not just that each `ApiClient` call site's `(METHOD, path)`
  exists in the backend's OpenAPI schema.

## [0.20.2] - 2026-09-02

### Changed

- `main.py`'s SSE event-dispatch block: three consecutive `elif` branches that all
  called `page.reload_views()` (for `library_changed`, `notification_changed`, and
  `comment_changed` events) combined into one compound condition — ruff SIM114,
  no behaviour change.
- `views/stats/stats_shared.py`: extracted `stats_content_column()` helper to
  eliminate the verbatim `ft.Column(scroll=ft.ScrollMode.AUTO, expand=True,
  spacing=12)` repeated across all 6 stats/ranking views — DRY fix, no
  behaviour change.

## [0.20.1] - 2026-09-01

### Fixed

- `export_data_view.py`'s status banner and `import_view.py`'s source
  picker now seed their container with the shared `loading_row()`
  placeholder and swap in the real content once the first response lands,
  instead of showing nothing or an empty bordered box for the round
  trip — matching the stale-while-revalidate convention every other view
  already followed. See `docs/design-decisions.md`.
- `branding/themes.py`'s `cache_splash_colors()`: the `isinstance(x, str)`
  guard meant to skip caching unresolvable color tokens never fired for
  `ft.Colors` enum values (they're `str` subclasses too), so themes using
  `ft.Colors.*` accents wrote non-hex tokens like `"amber400"` into
  `.splash_colors.json` — the native Dart loading screen silently failed
  to paint them. Now checks `.startswith("#")` instead.
- Two stale Flet API calls caught by the new test coverage below:
  `ranking_view.py`'s `ft.Tab(text=...)` → `ft.Tab(label=...)` (`text` is
  no longer a valid kwarg), and `profile_view.py`'s `ft.border.all(...)` →
  `ft.Border.all(...)` (the `border` module alias was removed).

### Testing

- Branch coverage raised from the 16% baseline to **97%** (`pytest --cov`,
  default marker set) — every view, widget, and dialog module built on the
  established pattern of constructing the real widget/view tree against a
  fake synchronous `Page` and a `MagicMock(spec=ApiClient)`, then walking
  the control tree to invoke closures directly. `api_client.py`,
  `share.py`/`share_image.py`, `views/ui.py`, `launcher.py`, and the
  `branding/` modules — previously untested or barely touched — are now
  at 95-100%. See `docs/backlog.md`'s Testing entry for what's left
  (E2E/visual/property breadth, not raw branch coverage).

## [0.20.0] - 2026-08-27

### Added

- Multi-session data sync: `main.py`'s SSE listener now dispatches
  `library_changed`/`comment_changed`/`notification_changed` events (in
  addition to the existing `settings_changed`) to `page.reload_views()`,
  gated to whichever route actually shows that data
  (`/library`+`/home`, `/notifications`, `/title`) — see renar-backend's
  matching new `events.publish` call sites.

### Fixed

- Image caching gap closed: avatars/profile backgrounds
  (`branding.avatar`/`background`) and cast/crew photos
  (`views/title/people_row.py`) now go through the same disk-cache-first
  path (`image_disk_cache.cached_path`/`warm`) `views/ui.py`'s
  `poster_image()` already used, instead of hitting the network on every
  render.

### Testing

- `pytest-cov` wired in for the first time (`[tool.coverage]` in
  `pyproject.toml`) — first real branch-coverage baseline: 16%.
- New property tests for `media_labels.format_air_date`,
  `episode_air_status_fact`, `upcoming_fact`, `show_years_fact`
  (`tests/test_property.py`).

## [0.19.0] - 2026-08-25

### Added

- Per-rewatch rating history (`views/title/rating_history_dialog.py`, new):
  long-press the rating arc (title/episode) to see every past watch-through's
  own rating and edit or clear any of them, backed by renar-backend's new
  `WatchEvent.rating`/`PATCH .../rewatch-events/{id}`. The rewatch history
  dialog (`rewatch_widget.py`) now excludes the first watch-through from its
  list (it isn't a rewatch) so its delete button can't be used to erase the
  record of the very first watch.
- Rewatching an episode/title that was never marked watched now surfaces the
  backend's rejection as a real error message ("Mark this as finished/Watch
  this episode before rewatching it") instead of the old silent
  create-the-first-watch fallback.
- Account deletion is now a 30-day (server-configurable) grace period, not
  instant: `edit_profile_view.py`'s delete flow calls the renamed
  `request_account_deletion` and routes back to Profile (not Login) — the
  session stays valid. Profile now shows a dismissible-by-cancel "Account
  deletion pending" banner with the days remaining, backed by the new
  `cancel_account_deletion`.
- Custom lists (`views/library/lists_view.py`, new): a "My Lists" tile on
  Profile, create/rename/delete a list, browse a list with remove and
  up/down reorder, and a shared "Add to list…" picker wired into both the
  Library grid's per-item menu and the title page's action row.
- Reviews (`views/title/reviews_widget.py`, new): a Reviews section on the
  title page, sibling to Comments — a composer (rating gauge + text, reused
  from `rating_widget.py`'s `build_rating_gauge`) shown only to whitelisted
  reviewers (`api.me()`'s new `can_review` flag), edit/delete on your own
  review, read-only for everyone else with no explanatory message for the
  hidden composer.
- Android release signing: `launcher.py`'s `_patch_android_signing_config()`
  wires `flet build appbundle` to sign with a release upload key read from
  four new `RENAR_ANDROID_*` env vars (see `.env.example`) — a no-op,
  debug-signed build when they're unset. Generating the actual keystore and
  creating the Play Console account are still separate, one-time manual
  steps.

### Changed

- Comments and Reviews on the title page (`title_view.py`) now share one
  `ft.Tabs` strip instead of stacking as two back-to-back sections —
  Comments selected by default, same content-swap shape as `social_view.py`'s
  Feed/Find/Following tabs. See `docs/design-decisions.md`.
- Reviewer badge (`branding.py`'s `reviewer_badge_icon()`, shown next to
  whitelisted reviewers' usernames): now renders before the premium/
  verified badge instead of after, and uses a plain `ft.Icons.STAR` instead
  of the original `HISTORY_EDU` — a custom clay-tablet mark was explored
  and shelved (see `docs/backlog.md`).

## [0.18.2] - 2026-08-21

### Fixed

- Own-comment "more" menu (`views/title/comments_widget.py`): a
  `PopupMenuButton` that only ever revealed a single "Delete" entry
  replaced with a direct delete icon button, same pattern already used
  elsewhere for single actions — one fewer tap, and matches how every
  other single-action row already works.

### Added

- E2E test (`tests/integration/test_e2e_comments.py`): posts a comment
  through the real UI, verifies it via the backend API, deletes it through
  the new delete icon button, and confirms it's gone — Playwright against
  the live Flet web renderer, no TMDB dependency (media seeded directly).
- Unit tests (`tests/test_comments_widget.py`): builds the real comment
  widget tree with a fake `Page` and a `MagicMock(spec=ApiClient)` to cover
  the own-comment/report menu structure and the delete action's success
  and error paths.

## [0.18.0] - 2026-08-21

### Added

- Desktop (Windows/Linux) registration: the Turnstile widget now opens in
  the system's default browser (`webbrowser.open`) instead of being
  silently skipped — `flet_webview` has no desktop `WebView` support at
  all, but the token-poll loop backing the widget doesn't care where the
  page is displayed. Shows a "Success!" badge once resolved, since the tab
  is no longer under the app's control to inline-update.
- Not-yet-released badges: `media_labels.upcoming_fact()` for a movie/show/
  season that hasn't premiered yet, and a matching "Unaired" callout on
  episode rows (`title_view.py`, `episode_view.py`), using
  renar-backend's newly-exposed `release_date`/`air_date` fields — replaces
  the previous silent disabled-checkmark-only treatment.
- `launcher.py`'s `_patch_android_manifest()`: adds
  `android:usesCleartextTraffic="true"` to the generated Android manifest
  on every build automatically, so the Turnstile widget's `http://` page
  keeps loading even after a template regen silently drops a hand-edit.

### Changed

- Turnstile widget poll interval `0.7s` → `1.6s` — each poll is now a real
  DB round-trip (backend's `turnstile_widget_sessions` table) instead of an
  in-memory lookup, so the interval matters more over a full 5-minute wait.
- Android/iOS/macOS Turnstile WebView explicitly enables JavaScript
  (`set_javascript_mode`) after mount — `webview_flutter` leaves it
  disabled by default, which silently prevented the widget's checkbox from
  ever rendering.
- Domain references (`README.md`, `docs/backlog.md`,
  `views/profile/legal_view.py`) updated from `renar.breren.com` to the
  now-registered `renar.app`.

## [0.17.5] - 2026-08-20

### Added

- Legal screen (`views/profile/legal_view.py`): TMDB's official logo now
  renders next to the required attribution sentence, per their attribution
  guidelines (previously text-only). New `assets/tmdb_logo.svg`, embedded
  base64 same as `badge_premium.svg`/`badge_verified.svg`.

### Fixed

- The downloaded TMDB SVG's gradient/class-selector fill rendered solid
  black in Flet's web canvas (class-based `<style>` selectors aren't
  resolved by its SVG renderer); flattened to a `fill="#01b4e4"` attribute
  directly on the path instead. See `docs/design-decisions.md`.

## [0.17.4] - 2026-08-20

### Fixed

- Explore (`views/lazy_list.py`): the "— End of the list —" tile on
  `max_extent`-based GridViews (Explore's results grid) was landing inline
  in whatever cell followed the last item instead of centered on its own
  row, because flet's `GridView.runs_count` field defaults to `1` (not
  `None`) and was being checked before `max_extent` — a grid that only
  sets `max_extent` still reported a truthy 1-column `runs_count`, so the
  row-padding/centering logic never ran. `max_extent` is now checked
  first.

- Home (`views/home/home_view.py`): the "in progress" list was mostly
  showing stale/incomplete data — see renar-backend's `[Unreleased]` fix to
  `list_media`'s Watch Next ordering for the root cause. Two related
  symptoms observed while chasing it are now mitigated defensively (no
  Python-side exception was ever found for either, so these are safety
  nets, not confirmed root-cause fixes): a failed first load (backend
  mid-restart, a dropped connection right at app start) now retries
  automatically with backoff instead of leaving the loading spinner
  stranded until the user manually navigates away and back; and the first
  successful render now schedules one extra `page.update()` shortly after,
  guarding against an occasional blank-first-paint client rendering glitch.

### Added

- New "Legal" screen (`views/profile/legal_view.py`, Profile → About →
  Legal): TMDB/TheTVDB data-source attribution (including TMDB's required
  verbatim API-terms sentence, left untranslated) and Privacy Policy /
  Terms of Service links — the latter greyed out with a "coming soon"
  label until those pages have a hosted URL (see renar-backend's
  `docs/backlog.md`).

### Changed

- `views/profile/about_view.py`'s "Legal & acknowledgements" card was
  split out into the new Legal screen above, so About Renar stays focused
  on the brand story (name, mark, palette) instead of sharing space with
  compliance boilerplate.

## [0.17.1] - 2026-08-19

### Added

- "Link to catalog" button and dialog (`views/title/relink_dialog.py`) for
  TV shows imported without a TMDB match — lets users search TMDB by name
  and pick the right entry, after which poster and episode tracking become
  available without re-adding the show from scratch.
- `CrossOriginIsolationMiddleware` in `serve_web.py` adds the
  `Cross-Origin-Opener-Policy: same-origin` and
  `Cross-Origin-Embedder-Policy: credentialless` headers required for
  Flutter's skwasm (multithreaded CanvasKit) renderer to boot. Without
  these, `SharedArrayBuffer` is unavailable and the loading spinner hangs
  forever with no console error — caught while driving the web renderer
  headlessly with Playwright.
- Integration test suite (`tests/integration/`): live backend + ApiClient
  contract tests, cross-module mock-transport wiring tests, Playwright
  end-to-end canvas tests (boot + full register/add/rate journey), visual
  regression baselines, and smoke tests.
- Property-based tests (`tests/test_property.py`, hypothesis): `is_future_episode`
  and `_tmdb_resize` invariants exercised across a wide generated input space.
- Snapshot tests (`tests/test_snapshot.py`): locale table sizes and
  `ApiClient`'s public method surface captured as baselines; intentional
  changes accepted by re-running with `UPDATE_SNAPSHOTS=1`.
- Pure-function unit tests for `home_view._visible_row_count`/`next_episode_label`,
  `lazy_list` grid padding math, `library_view` filter-key scoping and
  title helpers, `rating_widget` arc geometry and score banding,
  `rewatch_widget` tally shapes and timestamp formatting, `stats_shared`
  watch-time formatting and standing phrases, `ui.py` hex-color validation
  and email-confirm state helpers, and `welcome_view._spot_alignment`.

### Fixed

- `tests/integration/test_cross_module.py` was incorrectly marked
  `pytest.mark.integration`, which excluded these fast mock-transport
  wiring tests from the default `pytest` run even though they require no
  live backend or subprocess. Mark removed; 11 tests now run by default.
- `launcher.py`: replaced the only remaining `print()` call (Telegram APK
  delivery confirmation) with `_log.info()` — `print()` in production code
  is treated as a defect; the structured logger was already used everywhere
  else in that file.
- `tests/test_anti_abuse.py`: added two unit tests for
  `CrossOriginIsolationMiddleware` (headers present on all responses,
  response body/status not affected) — the middleware was previously
  exercised only by the full Playwright integration suite.

## [0.16.0] - 2026-08-18

### Fixed

- `mark_whole_show`: a season failing to bulk-mark no longer silently
  desyncs the show's progress — failed seasons are now collected and
  reported to the user instead of assumed to have succeeded.
- Season/episode check buttons could crash on construction under certain
  layouts; now built defensively so a missing icon state can't blow up
  the row.
- Unaired episodes can no longer be checked off (individually, via
  "mark earlier gap", or via "mark all") — the check button is disabled
  and greyed out until the episode's air date passes.
- Comment like/dislike reactions now show a busy state on the specific
  pill being toggled instead of leaving no feedback while the request
  is in flight.
- Explore: a failed background refresh no longer leaves stale
  in-library/rated badges on screen — the last good cached render is
  reapplied so badges stay correct even when the live fetch errors out.
- Explore and Library search fields: the clear ("x") icon now only shows
  once there's text to clear, instead of always being visible.
- Home hero card and continuing-row text now stretch to their column's
  full width, so long titles ellipsize instead of hard-clipping.
- Poster disk cache writes are now atomic (write-to-temp then rename)
  so a crash or restart mid-download can no longer leave a corrupt,
  half-written poster file behind.
- Library's grid view (fixed column count) now pads its trailing row
  with the "end of list" tile like Explore's grid already did — it was
  previously being dropped because column-count detection only handled
  the `max_extent`-based grid, not the fixed-`runs_count` one. The
  end-of-list tile is also now centered within its own row instead of
  appended flush to the last item, on both of `lazy_list.py`'s
  end-of-list code paths (chunked scroll completion and the short-list
  tail case).

### Added

- Confirm-email screen now reflects the account's actual remaining
  grace period (from `/auth/me`'s new `grace_days_remaining`) instead
  of always showing the static default, when that value is available
  from a fresh session restore or login.

## [0.15.0] - 2026-08-17

### Added

- Season share cards: the season row now has its own Share button, building
  a card from the show's backdrop and season/show poster (season title +
  episode count, no grade badge — Renar has no season-level rating).

### Changed

- Home's hero "continue watching" card: corner poster grown 44×66 → 64×96
  and the rings-style progress badge grown 48px → 64px diameter, so both
  fill more of the backdrop's empty top-left corner instead of reading as
  small against it. Ring stroke width now scales with badge size instead
  of a fixed 3px (hero: 8px, row badges: 4px), and within a badge the
  outer (series) ring is drawn 1px thicker than the inner (season) ring
  in the small row context, where the two used to read as mismatched
  thickness at that size.
- Reworked title/episode share cards to match `home_view.py`'s hero card:
  a short wide backdrop banner (or episode still), rendered at 2160×1200
  (2x a 1080×600 canvas, for a crisper export), with a bigger top-left
  poster tile, a solid accent corner pill for the type label, and
  title/meta over the bottom scrim — instead of a full-bleed poster behind
  a separate opaque sheet. The grade badge is now Renar's community
  average (falling back to TMDB), never the viewer's personal rating,
  floats over the open backdrop below the corner pill (clear of the
  bigger poster), and always shows — filled or in an explicit empty
  state — instead of disappearing when there's no score. TV show cards
  gain the same season/episode count and ongoing/ended (+ end year) facts
  the title page's own info section shows (`media_labels.show_facts()`,
  now shared by both), each on its own line rather than run together with
  the release date/episode tag. Episode cards also gained the viewer's own
  episode-label tag and the full air date in place of a bare year. The
  grade badge's source mark is now the actual Renar logo / TMDB favicon
  replica (matching `rating_widget.py`'s own badge), not the word "RENAR"/
  "TMDB". The branding mark (bottom-right) now leads with a bigger Renar
  logo, with the "RENAR" wordmark stacked below it instead of beside it,
  and dropped its rounded-panel background — a soft shadow/halo instead.
  Poster tile grown again (340×510 → 400×600). `media_labels.show_facts()`
  now guards against a null `total_episodes` (TMDB can carry a season
  count without an episode count yet) instead of formatting a literal
  "None episodes", and reports whether it actually appended an ongoing/
  ended fact (`(facts, status_ended)`) so a share card can color that one
  line green/red (Gruvbox's own accent green/red) without ever mistaking
  the season/episode fact for the status fact when there's no status to
  show.
- Reworked comment share cards to lead with the author (avatar ring, name
  color, premium/verified badge) instead of a bare initial letter below
  the quote, and added a like/dislike row. The header was then reworked
  again to match `_hero_card`'s own visual language instead of reading as
  a plain list row: it leads with the show/film poster (never an episode
  still — a 16:9 still forced into the 2:3 poster tile read soft/smeared),
  next to a tracked accent-colored `kind` eyebrow ("Film"/"TV Show"/"TV
  Show · Episode"), the show name as a subtitle for an episode comment,
  and a big title line (`"3×01 · Episode Name"` for an episode) — the same
  eyebrow/subtitle/title stack the title/episode/season cards use, in
  place of the earlier plain "COMMENTED ON" caption. The premium/verified
  badge now sits with more space after the username so it doesn't read as
  part of the name. The author row also gained the comment's own post
  date, a green "seen" checkmark when the commenter actually watched the
  title/episode (`Comment.seen_by_author`, new backend field — see below),
  and a small score-banded pill showing the commenter's own personal
  rating if they graded it (never TMDB's or the community average) — a
  thin divider tick separates that watch-stats cluster from the date so
  the checkmark doesn't read as dating the watch to the comment's own day.
  The like/dislike row no longer sits inside a separate tinted chip; the
  triangle and count are drawn as one mark, centered on a shared line. The
  footer now reuses `_branding_mark` (the same bottom-right logo-over-
  wordmark the title/episode/season cards end on, just smaller) instead of
  a comment-card-only inline logo+text footer.
- Backend: `GET/POST /comments` now returns `seen_by_author` and
  `author_rating` per comment — each commenter's own watch state and 1-100
  grade for the thread's title/episode, resolved from their own library
  entry/episode-watch row (`comments.py`'s `_build_watch_info`, batched
  once per request rather than per comment) and never another user's or
  TMDB's rating. Powers the comment share card's new seen glyph/grade pill.
- Title/episode/season share cards: the `kind`/show-name label no longer
  renders as a solid accent pill parked top-right (read as a UI chip glued
  onto the photo) — it's now a tracked eyebrow line sitting directly above
  the title, and for the season card specifically above "Season N", so a
  shared season card always identifies which show it's from. The grade
  badge now owns the whole top-right corner outright (bigger, r=72→108)
  and colors its progress arc by score band (`_score_color`, mirroring
  `compact_rating_chip`'s own bands, with a full rainbow sweep for a
  perfect 100) instead of a flat accent, with the number sitting closer to
  the arc's own center instead of low near the bottom edge. The season
  card also gained the show's own run-years ("2013–2019"/"2013–present")
  and ongoing/ended status, colored the same green/red as the title card
  (`media_labels.show_status_fact`/`show_years_fact`, split out of
  `show_facts()` so the season card can get the same status wording
  without a duplicate season-count line).
- Episode share cards now carry the show's own airing/ended status next to
  the show name (same subtitle treatment the season card already had),
  plus the episode's own aired/unaired fact — separate facts, since a
  still-airing show can have plenty of already-aired episodes and a
  soon-ending show can still have one unaired episode queued up
  (`media_labels.episode_air_status_fact`). Season share cards no longer
  reuse the show-level "Airing"/"Ended" wording for a season's own status
  (a season is never itself "ended" the way a cancelled show is) — now
  three states, "Unaired"/"Airing"/"Aired" (`media_labels.season_run_fact`,
  judged off the season's own first/last episode dates). All aired/airing/
  unaired facts get their own distinct color rather than sharing the
  show's red/green pairing: green for "airing"/an aired episode, a new
  muted blue for "unaired" (scheduled, not bad news), and a separate aqua
  for a fully-"aired" season so it can't be mistaken for a still-"airing"
  one by color alone.

### Fixed

- A comment's share card (and the comment tile itself) could show a stale
  personal rating right after rating a title/episode: `comments_widget.py`
  fetches the thread once and holds it in memory (`latest_cms`), while
  rating happens through the unrelated `rating_widget.py`/`open_rating_dialog`
  flow with no path back to refresh it — so the grade only updated once the
  thread happened to reload (leaving and re-entering the page). Added
  `refresh_my_rating()` to `build_comments`, which patches `author_rating`
  on the viewer's own comment(s) already in memory (walking replies too)
  and repaints locally with no extra network call; wired into both
  `episode_view.py`'s episode-rating flow and `title_view.py`'s
  `patch_item`/`rate_show` flow.
- Title and episode pages with no backdrop/still image collapsed straight
  back to the plain poster+title row, which also removed the "change
  backdrop"/"change episode still" edit button — an owned title or episode
  with no TMDB art (e.g. a brand-new in-production show) had no way to add
  a custom one. `backdrop_banner()` now renders a themed placeholder banner
  (no image, no zoom tap) whenever an edit button is available, so the
  affordance to add art stays reachable and the layout doesn't visibly
  shrink just because TMDB hasn't populated art yet.
- Swiping between episodes could jump to the wrong episode and then snap
  back, or appear to do nothing, on a quick or double-firing drag gesture.
  `load()` is a multi-request round trip run on a background thread, and a
  second swipe landing before the first one settled raced it: both calls
  read/mutated the same `season`/`episode` closure variables concurrently,
  so whichever response finished last silently overwrote the other.
  `episode_view.py` now tracks a `state["busy"]` flag set for the duration
  of a navigation (or the initial load) and drops any swipe that lands
  while one is already in flight.
- Comment share cards: the profile picture's circular mask, colored rim,
  and every other small hand-drawn shape on a share card (poster/thumbnail
  corners, the rounded quote panel, the premium crown/verified seal badge,
  the "seen" checkmark, the TMDB source glyph, the like/dislike triangles)
  rendered with a visibly jagged stair-step edge — Pillow's `ellipse()`/
  `polygon()`/`rounded_rectangle()` have no anti-aliasing, and only the
  grade badge already worked around it (drawing at 4x and downsampling
  with LANCZOS). Every other shape in `share_image.py` now draws the same
  way, each on its own small supersampled tile so a call site that used to
  draw straight onto the card's shared canvas (`_draw_badge_glyph`,
  `_draw_seen_glyph`, `_reaction_pill`'s triangle) now builds a local
  layer and composites it in instead.

## [0.14.0] - 2026-08-13

### Fixed

- Loading screen no longer appears to reload itself partway through a cold
  start. There were two pixel-identical loading screens — a Dart one covering
  Python's cold boot and a Python one in `main.py` covering session restore —
  and the hand-off between them was visible: Flet clears its `isLoading` flag
  when the client registers (long before Python has painted anything, leaving
  the screen blank) and then fades a newly-added `View` in over ~300ms.
  Measured on-device as 190ms of blank followed by a 730ms fade-in of an
  identical screen. `loading_page.dart` now renders the brand whenever there
  is no error to show rather than only while `isLoading` is set, and `main.py`
  paints no splash of its own on Android/iOS, leaving `page.views` empty until
  the real destination is known — one screen, one transition. Verified by
  frame-stepping a recorded cold start: 18.2s uninterrupted, single 215ms
  transition into the app.
- Desktop/web splash paints before `main()` awaits anything, and takes its
  colors from a small on-disk cache (`branding/themes.py`'s
  `cache_splash_colors`/`cached_splash_colors`) written on every theme apply.
  Reading the saved theme is a client round-trip, so awaiting it first left an
  empty screen; painting a fallback first instead made MaterialApp animate the
  correction as a full-screen cross-fade.
- `pulsing_logo()` and the Dart loading screen derive the breathing mark's
  phase from the wall clock (same 1800ms cycle, same 24 steps, same cosine
  curve) instead of from mount time, so the mark no longer restarts its breath
  when it is remounted.

### Changed

- Android 12+ splash icon (`assets/splash_android.png`/
  `splash_dark_android.png`) verified on an API-34 emulator — the physical
  test device is Android 11 and never exercises that code path.
- `README.md` documents `--tg`, corrects the built APK's filename, and warns
  against building with a bare `flet build`; `docs/design-decisions.md` gains
  the on-device verification recipe for startup changes and the list of traps
  this area has produced.

## [0.13.0] - 2026-08-11

### Added

- Rewatch history dialog: `views/title/rewatch_widget.py`'s
  `open_rewatch_history_dialog()` lists every individual rewatch
  (`GET /media/{id}/rewatch-events`, newest first) with its own delete
  button (`DELETE /media/{id}/rewatch-events/{event_id}`), reached by
  long-pressing the rewatch icon; a plain tap still logs/undoes the latest
  rewatch. `rewatch_icon_button` is a new canvas-drawn tally-mark glyph
  replacing the old plain "replay" icon. `ApiClient.list_rewatch_events()`,
  `delete_rewatch_event()`.
- Appearance colors screen: `views/profile/appearance_colors_view.py`
  (`/appearance-colors`) replaces `library_status_colors_view.py`, adding a
  second tab for the Upcoming screen's countdown-pill colors — four
  independent tier pickers ("urgent"/"soon"/"later"/"past") alongside the
  existing per-status Library colors, sharing one `/auth/me` +
  `/premium/palette` fetch across both tabs. `ApiClient.update_premium_style()`
  gained a `countdown_colors` param. `views/ui.py::countdown_pill()` renders
  the badge, shared between the live Upcoming row and this page's preview.
- Every premium color picker (status colors, pill colors, home progress
  colors, custom theme builder) now has a typed hex field next to its
  palette swatches (`views/ui.py::hex_color_field`/`color_picker_with_hex`,
  a new shared component collapsing three near-identical copies), instead
  of only being able to pick from the curated palette.
- Rating gauge: `views/title/rating_widget.py`'s `build_rating_gauge()`
  replaces the old boxed numeric field with a draggable 180° semicircle
  gauge (`ft.canvas`), whose displayed number doubles as a borderless
  typeable `TextField` — drag, tap, and typing all funnel through the same
  path. The rating dialog gained a "Remove rating" button (`on_save(None)`)
  to clear an existing rating instead of only being able to overwrite it.
  `rating_badges_row(page, badges)` renders any list of `(source_key,
  value)` pairs (currently `"overall"`/`"renar"`/`"tmdb"`).
- Explore's result grid now shows a compact rating chip per card (Renar
  community average, falling back to TMDB's when unrated), fetched in one
  batched `POST /media/ratings/batch` request per page instead of one
  `/media/ratings` call per card. `ApiClient.title_ratings_batch()`.
- `launcher.py`'s `_kill_stale_dev_processes()`: Windows-only, runs at the
  start of `main()` before `_clear_stale_build_output()` — sweeps orphaned
  `python.exe` dev-server processes (the underlying server `flet run`'s
  supervisor can leave running after its window is force-closed or its
  child fails to start) whenever no `flet.exe` window is currently open
  anywhere, so a later `uv run app` can't collide with a zombie holding the
  port.
- `launcher.py`'s Flutter loading page (`_patch_loading_page`) now resolves
  its background/progress-bar colors from the account's actual saved theme
  (read from `SharedPreferences` at runtime via a build-time
  theme→(bg, accent) table, `_theme_splash_table()`) instead of a hardcoded
  Gruvbox look.

### Changed

- **Rating scale: 1-10 → 1-100.** All personal ratings, community
  averages, and TMDB's rescaled `vote_average` now use a 1-100 integer
  range instead of 1-10 — see renar-backend's CHANGELOG for the server
  side. Deciles bucket the `GET /stats` rating distribution chart.
- Home progress style and appearance colors split across two screens:
  `home_progress_style_view.py` stays the style picker (rings/capsule/
  chips + its own season/series colors, with a live full-size preview and
  a distinct radio-dot "set as default" mark per style, separate from
  tapping a style to preview it); `appearance_colors_view.py` is the new
  home for the two picker-only screens (status colors, pill colors) as a
  tabbed page — see "Added" above. `library_status_colors_view.py` is
  deleted; its content lives in `appearance_colors_view.py`'s "Status
  colors" tab.
- `home_view.py`'s `render_hero_card()`/`render_continuing_row()` are now
  module-level functions (not closures) parameterized instead of closing
  over live data, so `home_progress_style_view.py`'s preview calls the
  exact same renderer real cards use rather than a hand-maintained mockup
  that could drift from it.
- `routers/upcoming.py`'s response (backend) now honors a premium user's
  custom poster override on Upcoming rows, matching every other screen —
  see renar-backend's CHANGELOG.
- Premium color pickers accept a typed hex directly, not just a palette
  swatch — the backend's `PALETTE` allowlist was relaxed to a hex-format
  check to match; see renar-backend's CHANGELOG.
- `[tool.flet.splash]` (`pyproject.toml`): the native OS-level splash
  colors changed from the app's Gruvbox default theme (`#fbf1c7`/`#282828`)
  to theme-neutral Material greys (`#fffbfe`/`#141218`) — this layer can't
  read the saved theme at all (baked in at build time, shown before Python
  or even the Flutter engine exists), so a Gruvbox-specific color read as a
  jarring flash for any account on a different theme. Matches the same
  fallback `_LOADING_PAGE_BG_LIGHT`/`_LOADING_PAGE_BG_DARK` already use, so
  the one unavoidable native-splash-to-real-theme flash isn't doubled by a
  second flash between two different greys.
- `GET /tmdb/credits` (backend) now returns every cast member and a
  department-tagged `crew` list instead of a capped 12 cast / 4 director
  list — see renar-backend's CHANGELOG.

### Removed

- `views/library/library_status_colors_view.py` — replaced by
  `views/profile/appearance_colors_view.py`'s "Status colors" tab.

## [0.12.0] - 2026-08-03

### Added

- Eight new built-in color themes: `solarized_dark`, `monokai`, `one_dark`,
  `everforest`, `everforest_light`, `catppuccin_latte`, `ayu_dark`,
  `ayu_light` — each with its own palette dict and generated icon asset
  (`src/renar_frontend/assets/icon-theme-*.ico`, produced by
  `branding-tools/gen_logo.py`). All use Flet/Material's seed-color scheme
  derivation (`ft.Theme(color_scheme_seed=…)`) rather than a hand-built
  `ft.ColorScheme`, following the same pattern as Nord and Dracula. The
  `solarized_dark` variant reuses Solarized's existing accent hues (by
  design — Solarized specifies its 16 accent values to be identical on
  both bases) with only `bg` and `gray` adjusted for the dark surface.
- Custom theme builder: `views/profile/custom_themes_view.py` (`/custom-
  themes`) and `views/profile/custom_theme_builder_view.py` (`/custom-
  theme-builder`), routed from `profile_view.py`'s new "Custom themes"
  tile. Build a theme from a seed color plus optional accent and Material
  role overrides; save, apply, share (base64 share code or `.json` file
  export), import from a pasted code or file, and delete. All storage is
  local (`SharedPreferences` via `branding.themes.CUSTOM_THEMES_LIST_KEY`/
  `CUSTOM_THEME_KEY`/`save_custom_theme`/`list_custom_themes`/
  `delete_custom_theme`/`apply_custom_theme`/`revert_to_last_theme`) with
  no backend round trip — see `docs/design-decisions.md` ("Custom themes
  are frontend-only"). Building new themes requires Premium; existing saved
  themes remain usable after a downgrade. The builder offers three
  coordinated input modes for the seed color (curated palette swatches,
  fixed-stop rainbow strip, direct hex field) with a live scoped-`ft.Theme`
  preview; the same modes are available per accent key and per Material role
  override.
- `views/ui.py` now exports `notice_row()` and `notice_card()` — a shared
  inline notice component (icon badge, left accent bar, optional trailing
  control, `animate_opacity`/`animate_size` 180ms ease for in-place
  transitions) used by `confirm_email_notice()` and `confirm_email_view.py`
  alike, replacing each screen's own hand-rolled notice box.

### Changed

- `gruvbox` (the default theme, key `"gruvbox"`) is now labeled "Gruvbox
  soft" instead of "Gruvbox (default)". The separate premium `gruvbox_soft`
  theme entry has been removed — it was backed by the same `GRUVBOX`
  accent palette, only differing in its background ladder (GRUVBOX_SOFT vs.
  GRUVBOX_MEDIUM); its "Gruvbox soft" label is now the default's own.
  Translations updated accordingly (`"Gruvbox (default)"` key replaced by
  `"Gruvbox soft"`). The old `icon-theme-gruvbox_soft.ico`/`.png` assets
  (under `branding-tools/logo_out/` and `src/renar_frontend/assets/`) are
  deleted.
- The "please confirm your email" nudge was reworked from a SnackBar
  (`show_confirm_email_banner`/`refresh_confirm_email_banner_theme` in
  `views/ui.py`) to a persistent in-layout widget (`confirm_email_notice()`
  in the same module). `main.py`'s new `build_view()` helper splices it
  onto qualifying screens (`_EMAIL_NOTICE_ROUTES = {"/home", *TAB_ROUTES}`)
  so it appears above the navigation bar rather than floating over content.
  The widget fades in on mount and fades+collapses out on dismiss, mutating
  the already-mounted control's own properties — a technique that works on
  ordinary page content but not on SnackBar (see `docs/design-decisions.md`).
  `apply_theme()` no longer needs a confirm-email refresh hook.
  `set_email_confirm_pending(page, on_confirm)` replaces the old
  `show_confirm_email_banner` call site in `auth_views.py`'s
  `complete_login`; `clear_email_confirm_pending(page)` is called on sign-
  out and on 401 (`handle_401`) to prevent a stale closure firing for the
  next user.
- `profile_view.py`'s theme picker dialog gained a segmented All/Light/Dark
  filter bar (inline, above the list) so the theme list — now 15+ entries
  — is browsable by mode without scrolling past the whole thing. Dialog
  width bumped from 300 to 340 to give the wider label column room;
  close button moved from `actions` into the title `Row` per the app-wide
  dialog-close convention.
- `upcoming_view.py`'s "Back to today" FAB moved from
  `View.floating_action_button` into a `ft.Stack` inside the view body
  (bottom/right-pinned). The Scaffold's FAB slot has no awareness of extra
  content `build_view()` may splice below the screen, so it would land on
  top of the confirm-email notice whenever it's showing; inside the Stack
  it's bounded by the Stack's own edge, which already shrinks correctly
  above the notice.
- `confirm_email_view.py`'s session-mode detection now uses
  `bool(api.token)` unconditionally instead of `bool(api.token) and not
  password` — the post-login grace-period nudge path leaves the password
  in the draft but already has a valid token, so it should use the
  session-token endpoints (`/auth/confirm-email-session` / `/auth/resend-
  confirmation-session`) rather than the credential-based ones.

### Fixed

- `profile_view.py`'s scroll restore and theme apply now catch `RuntimeError`
  (session closed mid-restore) and `Exception` (theme apply failure)
  respectively, instead of letting uncaught exceptions surface as silent
  console noise or, for theme apply, leaving the old theme on screen with
  no indication the switch failed. Theme-apply failures now also surface a
  user-visible snackbar ("Could not apply this theme").
- `profile_view.py`'s sign-out tile now calls `clear_email_confirm_pending()`
  before `api.logout()` + navigate, preventing a stale `on_confirm`
  closure (capturing the previous account's credentials) from surviving
  into the next login session.

## [0.9.0] - 2026-07-31

### Added

- `confirm_email_view.py` visually reworked into one shared screen for all
  four entry points (fresh registration, an expired-grace-period login
  block, a soft post-login/session-restore reminder, and the new voluntary
  path below), each with its own framing text/icon/color via
  `confirm_reason` (`register`/`login_blocked`/`login_reminder`/
  `voluntary`) instead of one generic "enter your code" screen. Adds a
  6-digit code field with a live fill-progress bar (replacing Flet's
  default character counter), boxed notice cards for both the account-state
  banner and the stale-code state, an "edit email" affordance inline under
  the target address, and a "Not {username}? Sign out" escape hatch for
  session mode (the only entry point where staying stuck here isn't
  otherwise escapable without confirming or waiting out the grace period).
- `confirm_email_view.py` gained a session-mode entry point: `main.py`'s
  session-restore routes a still-unconfirmed restored token straight into
  it (bearer-token `/auth/confirm-email-session` +
  `/auth/resend-confirmation-session`, no password re-prompt) instead of
  only reaching the view via fresh login/register.
- `profile_view.py`'s "Verify email" tile: shown only when `/auth/me`
  reports `email_confirmation_bypassed` (renar-backend auto-confirmed the
  account because registration didn't require it at the time). Routes into
  the same session-mode `confirm_email_view` with a distinct
  `confirm_reason: "voluntary"` — an offer, not a warning, since the
  account already works either way. See renar-backend's
  `docs/design-decisions.md` for the `email_confirmed` vs.
  `email_confirmation_bypassed` split.
- `confirm_email_view.py`'s "Resend code" now has a 60s client-side
  cooldown (with a live countdown label) after every send, so repeated
  clicks can't spam the endpoint between round trips — the backend's own
  3-per-5-minutes throttle (`email_confirmation.py`) remains the actual
  enforcement; this is just UX so a legitimate resend never has to wait
  for a 429 to find out it should slow down.

### Changed

- Mutating actions across `library_view.py` (status/favorite/watch-next-
  episode/remove), `notifications_view.py` (mark-read/delete/mark-all/
  delete-all), `comments_widget.py` (like/dislike/report), and
  `title_view.py` (episode watch toggles) now patch the already-rendered
  local list/tree from the action's own response instead of re-issuing a
  full `GET` and rebuilding everything just to reflect one field flipping
  — each PATCH/DELETE's response already carries what changed (or, for
  like/dislike, the new state is fully predictable since the two are
  mutually exclusive server-side), so there's nothing a refetch would
  learn that the local patch doesn't already know. Removes a second round
  trip that made a single tap feel laggy on a slow connection.
  `library_view.py`'s local patch also re-checks the item against the
  active type/status/favorites filters, so e.g. marking a "watching" item
  completed drops it out of the "watching" tab immediately rather than
  lagging until the next full refresh.
- `explore_view.py`'s "add to library" button now disables and shows an
  hourglass icon immediately on tap (reverting on error), since the add
  can take two sequential round trips (`tmdb_details` + `create_media`)
  before anything else visibly changes — previously nothing indicated the
  tap had registered, inviting a confused repeat click.
- `explore_view.py`'s and `library_view.py`'s search fields switched from
  `suffix`/bare `prefix_icon` to `suffix_icon` with zeroed
  `prefix_icon_size_constraints`/`suffix_icon_size_constraints`: the
  default 48dp Material tap-target box is taller than these dense fields'
  text row, so both the search and clear icons rendered visibly off-center
  against the hint/typed text; `suffix` also has no intrinsic baseline of
  its own, pushing the clear icon above the line entirely.
- `api_client.py`'s new `log_api_failure()` replaces `_log.warning(...,
  exc_info=True)` at every `except Exception` around an API call (~50
  call sites across `views/`, `main.py`, `anti_abuse.py`): a plain
  connectivity failure (`httpx.TransportError` — backend not running,
  DNS, timeout) now logs one concise line instead of a full traceback,
  since those are routine and expected, not bugs; a genuinely unexpected
  exception still gets the full `exc_info=True` dump.

### Fixed

- `main.py`'s session-restore was clearing `api.token` on a plain network
  failure (DNS/timeout/server unreachable) despite the adjacent comment
  explicitly saying not to — an offline user restarting the app mid-outage
  would come back online already logged out. The token is no longer
  touched on that path; only a 401 from the server clears it.
- `confirm_email_view.py`'s "Confirm" button didn't visually dim while a
  confirm/resend request was in flight (disabled but same opacity as
  enabled), and its "Edit email" button stayed clickable during that
  window — tapping it mid-request could fire a concurrent email-change
  call against the same in-flight code confirmation. Both buttons now
  share the same busy state.
- `confirm_email_view.py`'s "Not {username}? Sign out" row no longer
  renders with an empty username ("Not ? Sign out") if a future session-
  mode entry point ever omits it from the draft.
- `confirm_email_view.py` no longer shows the "code is stale, send a new
  one" state after navigating away (even just via the session-mode back
  button) and back with a code that's still well within its 15-minute
  TTL — the sent-at timestamp now survives same-run navigation
  (`page._auth_draft` / `page._persisted_confirm_code`) and a full app
  restart (`SharedPreferences`, loaded once at startup by `main.py`). See
  design-decisions.md's "A sent confirmation code survives navigating
  away and an app restart".
- `views/ui.py`'s `make_notifier` (the general snackbar toast) rendered as
  Flutter's stock pale Material default instead of this app's theme,
  since its `bgcolor` was left unset — same root cause as the
  confirm-email banner's own SnackBar theming fix, now applied here too
  via `surface_colors()`.

## [0.8.0] - 2026-07-28

### Added

- Login and saved-session restore now distinguish an IP-level block from a
  bad token: `login_view` and `main.py`'s startup session check treat a 403
  as "access blocked" and a 429 as "too many attempts", each with its own
  message, instead of falling through to the generic error text — and
  crucially, a 403/429 during session restore no longer clears the saved
  token (`main.py`), since the token itself may still be valid and the user
  just needs to wait it out. New locale keys in all four tables (GL/PT/ES/EO).
- Account settings sync across open sessions, pushed instead of polled:
  `main.py`'s `listen_for_events()` keeps a long-lived SSE connection open
  to renar-backend's new `GET /events` for the lifetime of a logged-in
  session (reconnects with backoff on drop), triggering an immediate
  `check_remote_settings()` the instant another session changes a
  rendering-affecting field (language, theme, progress/episode-label
  style, avatar/background, accent colors, status colors —
  `_RENDERING_FIELDS`) — no navigation or app-resume needed on the
  receiving end. The existing throttled (15s) poll-on-navigation stays in
  place as a fallback for when the SSE channel is down (proxy/firewall
  blocking it, backend restart). See `docs/design-decisions.md` and
  renar-backend's CHANGELOG for the server side and why SSE over a
  WebSocket

### Changed

- `open_alternate_image_picker` (`views/ui.py`), shared by the poster,
  backdrop and episode-still pickers, now takes a `current_url` param and
  marks the matching alternate tile with a solid primary-color mat behind
  the image (eats into the tile's own box rather than growing it, so the
  grid stays aligned) and a check badge on an opaque white backing circle —
  a same-hue border was tried first and reported invisible against a
  matching poster background — and dims the whole grid under `loading_row()`
  (not a generic `ProgressRing`) with every button/tile disabled for the
  duration of a request instead of relying on an easy-to-miss status line.
  Matching is by TMDB filename, not the full URL (a default episode still
  is served at `w300` while this picker's own alternates are `original`),
  and needed a renar-backend change (`Image.source_url`, migration
  `40c05acfeddb`, later fixed to also backfill on a dedup hit) since the
  re-hosted `/images/<hash>` URL has no relationship to the TMDB CDN URL the
  alternates grid compares against — see renar-backend's CHANGELOG.
  `open_poster_picker`/`open_backdrop_picker`/`open_episode_still_picker`
  (`image_pickers.py`) pass the new `*_source_url` fields through, falling
  back to the item's own default TMDB image when there's no custom override
  — so the default pick highlights too, not just a previously-chosen
  alternate
- `home_view`'s "also in progress" row count is now computed from the
  window's actual height (`_visible_row_count`) instead of a hardcoded 5/6,
  so a tall screen shows more rows and a short one doesn't need to scroll to
  reach "See full library"; re-renders (not refetches) on `page.on_resize`
- `open_zoom_dialog` (`views/ui.py`) no longer forces the popup into a
  caller-guessed aspect ratio (16:9 or a hardcoded 2:3) with letterboxing;
  only `width` is fixed and height follows the image's own aspect ratio, so
  the dialog hugs the image exactly. Its now-unused `height` parameter and
  `title_view.py`'s only caller passing it were removed

## [0.7.2] - 2026-07-28

### Fixed

- `i18n/translations.py`: added 10 missing translation keys to all four locale
  tables (GL/PT/ES/EO): `"Clear search"`, `"Source"`, `"Choose a source above
  first"`, `"Request a new export"`, `"Retry export"`,
  `"A full copy of everything Renar knows…"`,
  `"Available to every account…"`,
  `"Pick where your export is from…"`,
  `"{n} failed due to a server error, try re-running the import"`, and
  `"Profile settings"`. All were used via `_()` in `export_data_view.py` and
  `import_view.py` but absent from every locale, falling back to English for all
  non-English users. `tests/test_translations.py` now passes: 87 passed.

### Changed

- `views/profile/export_data_view.py` reworked: the two same-colored
  `primary_button()`s ("Request export" / "Download") that made the
  ready-to-download state indistinguishable from a fresh request are
  replaced with a single `action_btn` whose icon/tooltip/action swap per
  state (`_set_action`), with re-requesting a completed export demoted to
  a small `retry_link` text button instead of a second full-size slab.
  Status now renders as a left-accent-striped card (`status_card`) with a
  per-state icon and color (`_STATE_STYLE`: queued/processing/ready/failed)
  and an indeterminate progress bar while queued/processing, replacing the
  old plain `ProgressRing` + colorless status text. Adds a category-chip
  row (`_CATEGORIES`/`_category_chip`) listing what an export contains,
  reusing the same icon vocabulary `import_view.py`'s `KIND_ICONS["renar"]`
  uses for the mirror-image restore flow. Fixes the backlog item asking
  for a visually distinct ready-to-download state.

## [0.7.1] - 2026-07-27

### Added

- `views/profile/import_view.py` (moved from `views/library/`, route renamed
  `/import-tvtime` → `/import`, profile menu tile renamed "Import from TV
  Time" → "Import"): a source picker now shown before the file dialog,
  fetched from the new `GET /import/sources` and rendered as one card per
  origin with its brand mark, so the account can restore a Renar-native
  export (`.7z`, account migration/recovery) as well as migrate from TV
  Time — the picked source travels back as `claimed_kind` on upload
  (`ApiClient.import_data()`) and the backend cross-checks it against what
  the file's contents actually are, rejecting a mismatch with a clear
  "this looks like X, not Y" instead of guessing. Intro copy shortened into
  a pill instead of an unconstrained centered paragraph, the "Import from"
  caption replaced with a bordered fieldset card and an overlapping
  "Source" pill label, source card corners rounded further, and Renar's/TV
  Time's real logo marks now render bigger than their layout slot and bleed
  outward from it (`_MARK_SLOT`, `_RENAR_MARK_SIZE`, `_TVTIME_MARK_SIZE`,
  `_KIND_MARK_SIZE`) so the brand artwork stands out without growing the
  card itself
- `ApiClient.import_sources()`, `import_data()` (replaces `import_tvtime()`),
  `import_status()` (replaces `import_tvtime_status()`) (`api_client.py`)

### Changed

- `branding.primary_button()`: `bgcolor`/`color` are now per-state
  (`ft.ControlState.DISABLED` at 12%/38% opacity) instead of flat colors,
  so a disabled button actually renders dimmed instead of looking identical
  to an active one — affects every screen using `primary_button` (import,
  export, auth, edit profile)
- `ApiClient.download_export()` now returns `(filename, bytes)` instead of
  just `bytes` — the export archive is `.7z` now (was `.zip`) and the
  filename carries the build timestamp, both read from the server's
  `Content-Disposition` header rather than hardcoded; `export_data_view.py`'s
  save-to-disk flow passes the server-given filename through instead of a
  fixed `renar-export.zip`

## [0.6.0] - 2026-07-26

### Added

- Email confirmation flow: `views/auth/confirm_email_view.py`, a code-entry
  screen reached from `register_view()` right after account creation and
  from `login_view()`'s `do_login` when `/auth/login` 403s with
  `email_not_confirmed` past the grace period; both paths are credential-
  (username + password, read from `page._auth_draft`) not token-based,
  since an unconfirmed account past its grace period has no token to
  authenticate with. Supports editing a typo'd registration email
  (`do_edit_email` → `ApiClient.change_unconfirmed_email()`) and resending
  the code (`ApiClient.resend_confirmation()`)
- `ApiClient.confirm_email()`, `change_unconfirmed_email()`,
  `resend_confirmation()` (`POST /auth/confirm-email`,
  `/auth/change-unconfirmed-email`, `/auth/resend-confirmation`)
  (`api_client.py`)
- `views/auth/auth_views.complete_login()` — extracted the post-login
  sequence (persist token, fetch `/me`, sync language, clear the auth
  draft, navigate) shared by `do_login` and `confirm_email_view.do_confirm`;
  also now shows a "Please confirm your email address" snackbar when `/me`
  reports `email_confirmed: False` during the login grace period
  (`auth_views.py`)
- Cloudflare Turnstile captcha on registration: `views/auth/
  turnstile_field.py`'s `TurnstileField` wraps a `flet_webview.WebView`
  pointed at a backend-hosted widget page (`ApiClient.turnstile_widget_url()`),
  polling `ApiClient.turnstile_token()` until the page's own callback
  resolves a token. Skipped entirely on Windows/Linux desktop (no WebView
  support in `flet_webview`) and only configured when
  `registration_status()` returns a `turnstile_site_key`. New
  `flet-webview==0.85.*` dependency (`pyproject.toml`)
- `ApiClient.create_turnstile_session()`, `turnstile_widget_url()`,
  `turnstile_token()` (`POST /auth/turnstile-session`, `GET
  /auth/turnstile-widget/<id>`, `GET /auth/turnstile-token/<id>`);
  `ApiClient.register()` gained a `turnstile_token` param (`api_client.py`)
- `register_view()`: secret server-address reveal (same tap-the-name
  gesture as `login_view()`) via a new `server_field`/`toggle_server`/
  `name_tapped`, so the backend URL can be set from the register screen
  too, not only login (`auth_views.py`)
- Episode label style picker: `views/home/episode_label_style_view.py`, a
  premium-gated style picker (free "cross" `1×05`; premium "standard"
  localized `S01E05`, "literal" always `S01E05`, "verbose" `Season 1 ·
  Episode 5`) mirroring `home_progress_style_view.py`'s shape, wired at
  `/episode-label-style` and linked from `profile_view.py`
- `branding/themes.format_episode_label()`, `EPISODE_LABEL_STYLES`,
  `DEFAULT_EPISODE_LABEL_STYLE` — mirrors the backend's
  `premium.EPISODE_LABEL_STYLES`; `_SEASON_EPISODE_LETTERS` supplies the
  localized season/episode letters used by the "standard" style. Consumed
  by `library_view.season_episode_label()`, `home_view.next_episode_label()`,
  `upcoming_view.tile()` and `episode_view.build()`, each re-deriving the
  style from a fresh `/auth/me` on every load so a lapsed subscription
  can't keep a premium format showing indefinitely
- `ApiClient.update_profile()` gained an `episode_label_style` param
  (`api_client.py`)
- Library status colors: `views/library/library_status_colors_view.py`, a
  premium-gated per-status accent-color picker (Library card badge bar /
  progress fill) with a live `mini_card()` preview matching the real
  card's gradient + accent-bar styling, wired at `/library-status-colors`
  and linked from `profile_view.py`
- `ApiClient.update_premium_style()` gained a `status_colors` param
  (`{"watching": "#hex"}` sets one status, `{"watching": None}` clears it
  back to the theme default) (`api_client.py`)
- `library_view.py`: card status-accent bars now read per-status color
  overrides from `user.status_colors` (falling back to the existing
  `STATUS_ACCENTS` theme mapping) and render a subtle halo border
  (`branding.needs_halo()`) when the chosen color is a near-neutral that
  would otherwise vanish into the card's gradient
- Personal data export (GDPR Art. 20): `views/profile/export_data_view.py`,
  wired at `/export-data` and linked from `profile_view.py`; polls
  `ApiClient.export_status()` while queued/processing, then downloads via
  `ApiClient.download_export()` and saves through `ft.FilePicker`.
  Available to every account — premium only affects queue priority, never
  whether the export exists (backend `users/export_queue.py`)
- `ApiClient.request_export()`, `export_status()`, `download_export()`
  (`POST /export/data`, `GET /export/data/status`, `GET
  /export/data/download`) — `download_export()` bypasses `_handle`'s JSON
  decoding and returns raw zip bytes for the caller to write straight to a
  file (`api_client.py`)
- `ApiClient.upcoming()`/`upcoming_history()` gained a `media_type` param;
  `upcoming_view.py` gained a media-type tab bar (`MEDIA_TYPES`,
  `on_media_type_tab`), persisted per-account via
  `save_upcoming_filters()`/`load_upcoming_filters()` — same pattern as the
  new per-account filter persistence in `explore_view.py`
  (`save_explore_filters()`/`load_explore_filters()`)
- `upcoming_view.py`: a background-prefetched history window
  (`_INITIAL_HISTORY_LIMIT` = 100) makes the first "Load older" tap
  instant, but nothing splices into the visible list until tapped, so the
  view always opens on today. The insert's height is measured for real via
  `history_column`'s `on_size_change` (`on_history_size_change`) rather
  than pixel-estimated — two independent estimates were both observed to
  settle at different, wrong resting positions regardless of settle delay.
  The insert/scroll-correct sequence runs behind a small `hide_overlay`
  pill so the jump-then-snap isn't visible. Added a "Today"/"Coming up"
  section divider (`section_divider()`), and tapping a TV-show row now
  opens the specific `/episode` instead of always the base `/title`
  (`open_row()`)
- `import_view.py`: import stats now include comments and rewatches
  (`STAGES` gained "Importing comments"/"Importing rewatches"; new
  `_stat_tile()` result grid); a "What gets imported?" info dialog
  (`show_coverage_dialog()`, `IMPORTED_GROUPS`/`NOT_IMPORTED_GROUPS`)
  explains exactly what the TV Time import does and doesn't bring in, and
  why for each excluded item
- `branding.interactive_mark()` — generalizes the old `drawing_logo()`
  internals into a reusable tap-to-draw/double-tap-to-spin control; spin
  now uses a client-side `animate_rotation` transform (interpolated by
  Flutter) instead of the old 24-discrete-frame sprite sheet, since the
  ring layer is rotation-invariant to a whole-mark turn. `drawing_logo()`
  and `about_view.py`'s light/dark mark previews (`lockup()`) both now go
  through it; `ui.home_button()` switched from a plain `logo()` + ink
  ripple to `interactive_mark(..., auto_draw=...)`, so Home's appbar mark
  plays the draw reveal on mount and every other tab's home button plays
  it on tap
- `branding-tools/gen_logo_draw_frames.py` — packs the self-drawing reveal
  into the `logo_draw_frames_{dark,light}.bin` frame format, collapsing
  consecutive byte-identical frames (the start/end holds) into one packed
  entry with summed duration instead of storing duplicate PNGs
- `branding-tools/gen_logo_pulse_frames.py`, `gen_logo_pulse_svg.py`,
  `renar-mark-pulse.svg` — pulse-animation branding tools generating
  `logo_pulse_frames_{dark,light}.bin`; assets loaded lazily under
  `PULSE_LOGO_FRAMES`/`PULSE_LOGO_FRAMES_LIGHT` (kept as a ready-made
  fallback for `pulsing_logo()`, which currently uses a live Flutter
  transform instead)
- `assets/splash.png`, `assets/splash_dark.png` — static splash images (dark
  mark on light background / light mark on dark background) referenced by
  `[tool.flet.splash]` in `pyproject.toml` for the OS-level native splash
  screen before Flutter renders its first frame
- `main.py`: `page.views` is now cleared (not pushed) when navigating
  between bottom-nav tab routes (`TAB_ROUTES` from `views/nav.py`), so
  repeatedly switching tabs no longer grows the view stack — and each
  view's still-mounted background tasks — without bound
- `main.py`: all ~30 view modules now import lazily via a `_view()` helper
  that defers `importlib.import_module` until the route is first navigated
  to, cutting cold-boot import time (and the branded gap it covers before
  Flutter can render anything useful); `importlib` caches the module after
  the first call so repeat navigations don't re-import
- `main.py`: `pulsing_logo()` animated splash (logo + indeterminate progress
  bar) replaces the blank screen between `load_saved_theme` / `load_saved_lang`
  and session-restore; visually continues the Flutter-side loading page with
  the same logo size, bar position and colors to avoid a visible seam
- `main.py`: login token now stored in `flet_secure_storage.SecureStorage`
  (OS keystore — Keychain on iOS/macOS, Keystore on Android, DPAPI on
  Windows) instead of plain `ft.SharedPreferences`; new
  `flet-secure-storage==0.85.*` dependency
- `main.py`: new routes wired — `/confirm-email` (`confirm_email_view`),
  `/episode-label-style` (`episode_label_style_view`),
  `/library-status-colors` (`library_status_colors_view`), `/export-data`
  (`export_data_view`)
- `launcher.py`: `_patch_startup_screen()` — patches Flet's generated
  `build/flutter/lib/main.dart` to flip `showAppBootScreen` and
  `showAppStartupScreen` to `true` and replace their generic messages with
  Renar-branded ones; idempotent, only does real work after a `flet` version
  bump wipes the template
- `launcher.py`: `_patch_loading_page()` — replaces Flet's generic grey
  loading page (shown while Dart's pub solve runs and Python is first
  bootstrapped) with a branded variant: the Renar mark (base64-encoded
  `icon_small.png` / `icon_small_light.png`) centered on the correct
  Gruvbox light/dark background with a matching primary-color progress bar;
  patches Flet's global pub-cache copy (resolved via `package_config.json`)
  so the change survives between builds of the same flet version; idempotent
  via a header marker
- `launcher.py`: `_run_flet_build()` — wraps `flet_main()` and swallows
  `SystemExit(0)` so `build()` can continue after a successful `flet build`
  (flet's own `cleanup()` calls `sys.exit` unconditionally on success and
  failure; a bare `flet_main()` call therefore never returns, silently
  skipping every post-build step)
- `launcher.py`: `_stage_flutter_extensions()` — copies installed Flutter
  extension packages (e.g. `flet_webview`) from the active venv's
  `site-packages/flutter` directory into `build/flutter-packages` before
  `dart run serious_python:main package`, so a clean build with path
  dependencies in the generated pubspec succeeds in one invocation
- `launcher.py`: `_verify_android_dependencies_bundled()` — post-build
  check that every expected ABI's APK contains
  `lib/<abi>/libpythonsitepackages.so` (third-party Python packages) and
  that `certifi` is present inside it; raises `SystemExit` with a clear
  diagnostic instead of producing a silently broken APK that only crashes
  on-device
- `launcher.py`: `build()` now runs a second `_run_flet_build()` when either
  `_patch_startup_screen()` or `_patch_loading_page()` returns `True` (first
  build after a flet version bump, or a clean checkout); the first build
  compiled from unpatched files, so the re-run applies the patches properly
- `views/title/mark_earlier_dialog.py` — two confirmation dialogs:
  `open_mark_earlier_dialog()` (offered when marking an episode that skips
  unwatched earlier ones) and `open_unmark_later_dialog()` (offered when
  unmarking an episode that has later watched ones)
- `episode_view.py`: `mark_earlier_gap()` scans the current season's episode
  list plus all earlier seasons (via a parallel `ThreadPoolExecutor` fetch)
  and offers `open_mark_earlier_dialog()` when unwatched gaps exist before
  the episode just marked; `mark_later_gap()` does the reverse (filters
  `watched_all` for later watched episodes and offers
  `open_unmark_later_dialog()`); `watched_all` now stores the full show
  watch history as `{(season, episode): watch_record}` so gap detection
  needs no extra API calls
- `media_labels.py`: `status_label()` gains a `show_status` param; returns
  "Caught up" (not "Finished") when `status == "completed"`, `media_type ==
  "tv_show"`, and the show's TMDB production status is not in
  `SHOW_ENDED_STATUSES` (i.e. the show is still airing). `status_options()`
  passes `show_status` through; callers in `title_view.py`,
  `user_profile_view.py` and `library_view.py` supply it
- `lazy_list.py`: `_commit(page, mutate)` schedules any UI-tree mutation onto
  the page's own event loop via `page.run_task` instead of calling
  `column.controls.extend` / `page.update()` directly from the worker thread;
  a "Loading more…" tile is shown while the next chunk is being fetched and
  removed before the real rows land; a "— End of the list —" indicator is
  appended once the list is fully exhausted; `_gridview_columns()` estimates
  the current column count for `max_extent`-based `GridView`s so
  `_row_filler()` can pad the last real item onto a full row before the end
  indicator
- `home_view.py`: "also in progress" row expanded from 3 to 5 items;
  `list_media()` now passes `order_by="last_watched"` so the hero + row
  reflect actual recency, not insertion order
- `.env.example`: documented `FLET_SERVER_IP` (host to bind the web server
  to; `uv run web` only)
- All five locale tables (GL, PT, ES, EO; EN is implicit) updated with
  strings for email confirmation, Turnstile, episode label styles, status
  colors, data export and the updated import-coverage dialog

### Changed

- `views/status_chips.py`: `build_status_chip_bar()` split into a generic
  `build_chip_bar(filters=...)` plus the existing status-specific wrapper,
  so `upcoming_view.py`'s new media-type tab bar can reuse the same
  chip-rendering code
- `library_view.py`/`home_view.py`: the premium-prefs dict fetched from
  `/auth/me` (`load_premium_prefs()`/`prefs`) now also carries
  `episode_style` alongside the existing progress-style/color prefs
- `views/ui.home_button()` no longer uses a plain `ink=True` ripple as tap
  feedback; tapping it now plays the self-drawing reveal via
  `interactive_mark()` instead
- `episode_view.py`: separate "Mark as rewatched" `ft.IconButton` (replay
  icon) removed from the actions row; rewatch is now triggered by long-
  pressing the watched checkmark (already checked → long-press logs a
  rewatch; rewatch count shown as a badge on the checkmark). Tapping the
  checkmark while `rewatch_count > 0` decrements the count by one instead
  of fully unwatching — fully unwatching requires tapping down to zero first
- `title_view.py` episode rows: the separate rewatch button removed; long-
  press on the checkmark logs a rewatch (badge shows the count). Episode
  number badge replaces the rewatch button slot; each row is wrapped in a
  `row_container` with `border_radius=8` for a cleaner separator
- `title_view.py` info layout: genres now appear first (fastest "what is
  this" scan), then the compact facts line, then ratings — previously
  ratings led and genres came last
- `title_view.py`: tracking controls (status dropdown, grade, rewatch, etc.)
  now wrapped in a `SURFACE_CONTAINER_HIGHEST` card with `border_radius=12`
  when the title is in the user's library; untracked "Add to Library" row
  stays unstyled
- `branding/__init__.py`: frame sets (`DRAW_LOGO_FRAMES`, `SPIN_LOGO_FRAMES`,
  etc.) now lazy-loaded on first access via PEP 562 `__getattr__` instead
  of decoded at import time; only the screens that actually need them pay
  the decoding cost (cutting cold-boot import cost for logged-out sessions
  that never reach those screens)

### Fixed

- `auth_views.py`'s `do_login`: the "Cannot reach {url} — check the server
  address" error only names the configured backend URL once the secret
  debug tap has already revealed `server_field`; otherwise a generic
  "Cannot reach server — is the backend running?" is shown, so the
  configured backend address isn't disclosed to a user who never opened
  debug mode
- `home_view.py`'s hero card and "also in progress" rows: the mark-watched
  button/tooltip always read "Mark next episode watched", including for
  films, and `watch_next_episode()` only ever sent `episodes_watched`
  (transitioning to `completed` only when `eps >= total_episodes`, a
  condition that's never true for a film since `total_episodes` is a
  TV-show-only field) — so tapping it on a film silently incremented
  `episodes_watched` forever without marking it watched. Now branches on
  `item["media_type"]`: films show "Mark as watched" and send
  `{"status": "completed"}` directly
- `main.py` session restore: an HTTP 401 response (token explicitly rejected
  by the server) now clears the saved token; a network/timeout error does not
  — the token itself is likely still valid and clearing it would log out an
  offline user who just can't reach the backend right now
- `title_view.py`: scroll position lost whenever `episode_row()` toggled
  a watch state and triggered a full `body.controls` rebuild (which resets
  the scroll offset); pixel offset now tracked via `body.on_scroll` and
  restored asynchronously after each rebuild via `body.scroll_to(duration=0)`
- `episode_view.py`: episode label style now applied to the episode page's
  title text (previously always showed the free-tier `1×05` format regardless
  of premium subscription)
- `serve_web.py`: `.env` file was loaded after `anti_abuse` was imported,
  so `RENAR_INTERNAL_SECRET` (and other `RENAR_*` settings read at import
  time) always read stale/missing values from the environment; load order
  corrected — `load_dotenv` now runs before any `RENAR_*`-reading import

## [0.5.0] - 2026-07-18

### Added

- "About Renar" page (`views/profile/about_view.py`, linked from Profile →
  About): the story behind the name, the mark, and the palette, in every
  supported language; hero logo collapses into the appbar mark on scroll;
  brand-palette swatches show light/dark pairs with correct grounds regardless
  of the current in-app theme
- `image_disk_cache.py` — persistent on-disk poster/avatar cache for
  desktop/mobile; the web build gets this for free from the browser's HTTP
  cache. A bounded 4-worker `ThreadPoolExecutor` and shared `httpx.Client`
  back the cache so a cold grid doesn't open a new TCP+TLS connection per
  image; missed posters are fetched fire-and-forget while the current render
  already shows them over the network
- `drawing_logo()` in `branding/__init__.py` — self-drawing spiral reveal:
  rings appear, the centre dot pops in, the spiral traces out to the tip, then
  holds. Plays once on mount; tap to replay (ignores taps while mid-reveal so
  spamming can't pile up overlapping animations). Used on the login screen
  (replacing the static logo) and the About hero
- `animated_logo()` in `branding/__init__.py` — continuously spinning mark for
  loading states (library overlay, Explore spinner, login/register busy ring,
  `loading_row()`); loops until the control unmounts
- Both animated variants use frame-by-frame PNG playback loaded from packed
  binary assets (`logo_draw_frames_{dark,light}.bin`,
  `logo_spin_frames_{dark,light}.bin`): `[u16 frame count][u32 PNG len][u16
  duration ms][PNG bytes]...`. GIF and WebP both looped indefinitely regardless
  of loop-count encoding; stepping stills under our own control is the only way
  to guarantee "plays once, then stays still"
- `loading-animation.png` — APNG file for the Flet web PWA splash screen
  (browsers sniff the file signature, not the extension, so it plays as a
  spinning mark instead of a static frame)
- `branding-tools/` — offline Python toolchain for regenerating the Renar mark
  as PNG/ICO/SVG/animated-frame assets: `gen_logo.py` (static mark geometry),
  `gen_logo_draw.py` (frame sequence for the self-drawing reveal),
  `gen_logo_spin_frames.py` (spin loop frames), `gen_logo_animated.py` and
  `gen_logo_draw_svg.py` (SVG variants), `logo_video.py` (video export)
- All five locale tables (GL, PT, ES, EO; EN is implicit) updated with the
  full "About Renar" page strings

### Changed

- **Image loading architecture**: `ApiClient.poster_b64()`/`image_b64()` →
  `poster_src()`/`image_src()`. Images now load by URL directly in `ft.Image`
  instead of being fetched server-side (Python), base64-encoded, and inlined
  into the control tree. TMDB posters route through the same-origin
  `/tmdb/image/...` proxy; backend images (`/images/<hash>`) get the base URL
  prefixed. Each `page.update()` for a chunk of rows used to serialize the full
  image bytes as text (~1.2 MB of base64 per 30-row `w342` chunk); with URL
  sources the client fetches and caches images itself. See
  `docs/design-decisions.md` for the full rationale
- `ApiClient` lost its second image-fetch connection pool (`_img_client`), the
  in-memory poster dict (`_poster_cache`), and the prefetch thread pool
  (`_prefetch_pool`); `prefetch_posters()` and `prefetch_images()` removed
  (`api_client.py`)
- `ApiClient.books_search()`/`books_trending()` and the five
  `youtube_*()` methods removed — books and YouTube are no longer exposed in
  this frontend (scope narrowed to films and TV shows)
- `views/lazy_list.fill_chunked()` signature: dropped `api` and `poster_size`
  params; poster prefetching was the only caller-controlled concern and is now
  handled by `image_disk_cache.py` (`lazy_list.py`)
- `views/ui.loading_row()` renders `animated_logo(40)` instead of a
  `ProgressRing`; accepts a `page` arg to pick the light/dark frame set
- `views/ui.poster_image()` passes a URL `src` to `ft.Image`, checks
  `image_disk_cache.cached_path()` for a local file first, and calls
  `warm()` on misses; always returns a `ft.Container` (never a bare
  `ft.Image`) so the themed bgcolor placeholder shows while the image loads
- `views/ui.open_zoom_dialog()` shows the dialog immediately with the URL
  image instead of blocking a background thread to fetch bytes first
- `views/ui.backdrop_banner()` gained `size`/`zoom_size` params so episode
  stills (max `w300`) and backdrops (max `w780`) can each specify their
  valid TMDB bucket
- `branding.avatar()` and `branding.profile_header_stack()` switched from
  `image_b64` to `image_src` (`branding/__init__.py`)
- `branding/brand_flet_web.py`: fixed incorrect mapping that was copying
  `icon-192.png` in place of `loading-animation.png`; the actual APNG file
  is now used
- Explore: Books and YouTube tabs removed; "All" merges film + TV only; search
  hint changed from "Search films, shows & books…" to "Search films & shows…";
  loading spinner replaced with `animated_logo(24)` (`explore_view.py`)
- Explore: `load()` now starts the library-keys fetch concurrently with the
  catalog fetch instead of sequentially before it, removing a full extra round
  trip from every cold Explore visit (`explore_view.py`)
- Login screen: static `logo(96)` replaced with `drawing_logo(96)`; the
  secret-tap gesture moved from the logo to the "Renar" text label (the
  drawing logo needs its tap to replay the reveal) (`auth_views.py`)
- Login and register screens: `ProgressRing` busy indicator replaced with
  `animated_logo(24)` (`auth_views.py`)
- Library loading overlay: `ProgressRing` replaced with `animated_logo(40)`;
  a `_MIN_SPINNER_MS` = 400ms floor prevents the spinner flashing for a single
  frame on fast local responses (`library_view.py`)
- `media_labels.py`: book-specific feed verb overrides (`_BOOK_VERBS`) removed;
  `TYPE_ICONS` entries for `youtube` and `book` removed; `status_verb()` is now
  type-neutral
- All views: `fill_chunked()` calls updated to drop `api`/`poster_size` params;
  `loading_row()` calls updated to pass `page`; `api.prefetch_posters()`/
  `prefetch_images()` call sites removed

### Fixed

- Explore grid cards requested TMDB's `w342` posters (~40 KB) for ~150 px cells
  instead of the closest `w154` bucket (~10 KB) — a 4× reduction in bytes
  fetched per card (`explore_view.py`)
- The "already added" library-keys fetch ran sequentially before the catalog
  fetch on every cold Explore visit; the two now run concurrently, removing a
  full extra round trip from the first visit of a session (`explore_view.py`)
- `loading-animation.png` was never actually served on the Flet web PWA splash:
  `brand_flet_web.py`'s COPIES list was copying `icon-192.png` to that path,
  so the spinner slot showed a static icon instead of the APNG animation
  (`branding/brand_flet_web.py`)

### Removed

- `tests/test_comments_widget.py` — test file deleted (the `comments_widget`
  module and its `CommentsWidget` class are unchanged and still present; this
  test covered the thread-flattening helper which is now tested via
  integration only)

## [0.4.0] - 2026-07-18

### Added

- `ApiClient.list_media_keys()`/`get_media_by_tmdb()` (`GET /media/keys`, `GET /media/by_tmdb`)
- Edit profile: username and email each get their own inline save button instead of only
  a combined "Save changes" (`edit_profile_view.py`)

### Fixed

- App icon now switches with system light/dark mode: iOS dark/tinted appearances and
  Android 13+ themed (monochrome) icon were never wired into the launcher-icon build
  config, so the icon stayed static regardless of the phone's theme (`pyproject.toml`,
  new `assets/icon_ios.png`)
- Android 13+ themed icons only render on launchers that implement that API (Pixel,
  OxygenOS, …) — Samsung One UI and Xiaomi MIUI/HyperOS never picked up the fix above.
  Added `flutter_packages/icon_theme_switcher`, a local Flutter plugin that swaps an
  `activity-alias` pair (flat light/dark launcher icons) via `PackageManager`, so the
  icon follows system theme on every launcher
- `icon_theme_switcher` only re-synced the icon on Flutter engine attach (cold launch);
  since `MainActivity` declares `configChanges="...|uiMode"`, Android never recreates
  the activity on a theme change, so the icon never updated after first launch. Now
  also listens for `onConfigurationChanged`, so it re-syncs on every theme toggle,
  foregrounded or backgrounded (actual home-screen refresh still depends on the
  launcher app's own icon-cache rescan, which some OEM launchers throttle)
- `icon_theme_switcher`'s install-time default alias was light; swapped so the dark
  alias starts enabled, matching the app's dark default theme (`AndroidManifest.xml`)
- The app's own default `android:icon` (adaptive icon: pale `icon.png` foreground on a
  white background) is what `PackageInstaller` and the app-info screen show — the
  `icon_theme_switcher` aliases never reach those surfaces. Its background is now
  `#222222` instead of white, so the pre-launch/install icon isn't washed out
  (`adaptive_icon_background` in `pyproject.toml`)
- Disabled register button now renders visually greyed out instead of looking enabled
  (`auth_views.py`)
- Library-key prefetch and stats-ranking fetch failures are now logged instead of being
  silently swallowed (`explore_view.py`, `stats_view.py`)
- `lazy_list.py` no longer aborts an entire batch render when a single row builder raises;
  the failing item is logged and skipped

### Changed

- Home appbar logo enlarged (`logo(28)` → `logo(34)` in `home_view.py`) within its
  existing 56×56 tap target
- `ui.home_button()` (Library, Explore, Upcoming, Stats, Profile) was left at
  `logo(28)`, so the appbar logo was smaller on every tab except Home; matched to
  `logo(34)`
- Project renamed from Xoutaim to Renar: package `xoutaim_frontend` →
  `renar_frontend`, PyPI/project name `xoutaim-frontend` → `renar-frontend`,
  Flet `product` "Xoutaim" → "Renar", and every `XOUTAIM_*` env var (frontend
  port/API URL/build API URL, anti-abuse guard settings) → `RENAR_*`.
  Subdomain decided as `renar.breren.com` (see `docs/backlog.md`, Publishing
  section)
- `explore_view.py`'s "already in my library" check now uses `list_media_keys()` instead
  of fetching the whole library via `list_media()`; `title_view.py`'s detail lookup now
  uses `get_media_by_tmdb()` instead of scanning the whole library for a `tmdb_id` match;
  `home_view.py`'s "continue watching" row now passes `limit=6` — all three needed
  updating once the backend's `list_media` stopped defaulting to unbounded (see
  renar-backend's CHANGELOG)

- Regrouped the flat `src/renar_frontend/` root files and the flat `views/`
  directory into Common-Closure-Principle subpackages (`i18n/`, `branding/`,
  `views/auth/`, `views/home/`, `views/library/`, `views/title/`,
  `views/profile/`, `views/social/`, `views/stats/`, `views/premium/`);
  cross-cutting infra and shared widgets stay at their original root level
  (see `docs/design-decisions.md`)
- Extracted the three near-identical image-picker modules (`poster_picker.py`,
  `backdrop_picker.py`, `episode_still_picker.py`) into a shared
  `views/image_pickers.py` implementation
- Extracted duplicated avatar-display and follow-button logic out of `profile_view.py`,
  `edit_profile_view.py`, `user_profile_view.py`, and `social_view.py` into shared
  `branding.tappable_avatar()` and `views/ui.make_follow_button()` helpers

### Added

- Unit tests for `image_meta.py` and the pan/crop arithmetic in `image_position_dialog.py`

## [0.3.0] - 2026-07-17

### Added

- Welcome onboarding tour (`welcome_view.py`) shown once after first login/registration,
  gated server-side by `has_seen_welcome` so it doesn't reappear on other devices
- Server-side paginated library and following/followers fetches (`limit`/`offset`/
  `favorites_only`); `fill_chunked` gained `load_more`/`suffix` params to support it
- Secret server-address gesture on the login screen (rapid logo taps reveals/hides it)
- Periodic permaban re-sync loop (`anti_abuse.py`): `_sync_loop` re-pulls the backend's
  ban list every `RENAR_ABUSE_SYNC_INTERVAL_SECONDS` (default 3600 s) so a ban recorded
  only on the backend after this process started is picked up without a restart; merge is
  additive-only (permabans never removed, temp-ban expiry takes the later of local vs.
  incoming)
- Invite-only registration gate: `register_view` calls `registration_status()` on load and
  shows an `invite_code` field when `invite_only` is set; the login screen's Register link
  is hidden when `registration_open=false`
- `ApiClient.registration_status()` — unauthenticated `GET /auth/registration-status`,
  used to gate the signup form before the user submits anything
- English (`en`) registered as a first-class language in `translations.py` via an identity
  table (`EN = {key: key …}`) so the fallback locale is swappable rather than implicit
- Four `_sync_once`/merge-semantics tests in `tests/test_anti_abuse.py`: picks up a
  backend-only permaban, never shortens a known temp ban, extends an unknown temp ban,
  tolerates a sync failure without touching existing state

### Changed

- Ranking label and rank-badge lock state now driven by the backend's ranking
  metrics response instead of hardcoded strings
- Flet app org identifier renamed `com.renar` → `com.breren` in `pyproject.toml`
- `ApiClient.register()` now accepts an optional `invite_code` keyword arg, forwarded in
  the JSON body only when set

## [0.2.0] - 2026-07-15

### Added

- Home view: "continue watching" hero card + list, progress ring/capsule/percent
  style picker with premium color pickers
- Premium page: avatar ring / username color pickers, verified-badge request,
  profile background upload; poster/backdrop/episode-still pickers (TMDB
  alternate or upload, premium-gated) with drag-to-crop positioning
- Stats split into overview + detail pages (activity, genres, ratings, shows,
  ranking leaderboard) backed by `stats_shared.py`
- Own guarded web server (`anti_abuse.py` + `serve_web.py`, `uv run web`)
  replacing `flet run --web`: honeypot permaban, flood strikes forwarded to
  the backend's `/svc/bans` and `/svc/strikes`
- Full test suite under `tests/` (translations, media labels, `ApiClient`
  caching, anti-abuse guard, comment thread flattening, navigation helpers)
- `RENAR_BUILD_API_URL` (`.env.example`) baked into packaged builds by
  `uv run build`, since packaged builds have no runtime `.env`
- Localization: English, Galego, Português, Español, Esperanto, with a
  language picker in the profile view (`i18n.py`, `translations.py`)
- `uv run app` / `uv run web` launcher entry points that read the serve
  port from `RENAR_FRONTEND_PORT` (`.env`) instead of a random free port
- `.env.example` documenting `RENAR_FRONTEND_PORT` and `RENAR_API_URL`
- Episode detail page (still image, synopsis, guest cast, comments),
  browsable even for shows not yet in the library
- Shared comment threads (title and episode pages) with likes
- Shared 1-10 slider rating dialog for shows/films and individual episodes
- Chunked/lazy list rendering so posters load on scroll instead of all at
  once on first paint
- Shared horizontally scrolling cast/crew and guest-star row component
- Shared status filter chip bar (library and upcoming views)
- On-disk poster/avatar cache (`api_client.py`), so a cold start no longer
  re-downloads images already fetched in a previous run
- Bulk episode watched/unwatched toggling and rewatch tracking, per-title
  and per-episode ratings, and comment thread endpoints in `ApiClient`

### Changed

- Migrated Flet 0.28.3 → 0.85.3 (async `SharedPreferences`,
  `show_dialog`/`pop_dialog`, `Padding`/`Alignment` renames)
- Reworked library, title, episode, stats, social, and profile views to
  share the new UI components instead of duplicating layout code
