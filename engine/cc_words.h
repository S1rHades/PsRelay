// The Control Center's words in the languages of the menus (v2.41; the menus'
// own are in psrelay/ui/web/words.js, and the same word is used in both).
// A text that isn't here is shown as it is. Rows with %d and the like must
// keep them, in the same order, in every language: a test checks that. In
// Arabic, \u200E keeps a number and its unit in order.
#ifndef PSRELAY_CC_WORDS_H
#define PSRELAY_CC_WORDS_H

#include <stdbool.h>
#include <string.h>
#include <wchar.h>

enum { CC_EN, CC_FR, CC_DE, CC_AR, CC_LANGS };
static int cc_lang = CC_EN;

__attribute__((unused)) static void cc_set_lang(const char *code)
{
	cc_lang = !strcmp(code, "fr") ? CC_FR : !strcmp(code, "de") ? CC_DE : !strcmp(code, "ar") ? CC_AR : CC_EN;
}

static const wchar_t *const cc_words[][CC_LANGS] = {
	// How the stream is going
	{L"Measuring", L"Mesure en cours", L"Wird gemessen", L"جارٍ القياس"},
	{L"Breaking up", L"Instable", L"Instabil", L"غير مستقر"},
	{L"Smooth", L"Fluide", L"Flüssig", L"سلس"},
	{L"%d frame lost", L"%d image perdue", L"%d Bild verloren", L"إطارات مفقودة: %d"},
	{L"%d frames lost", L"%d images perdues", L"%d Bilder verloren", L"إطارات مفقودة: %d"},
	{L"%d frame lost in the last minute", L"%d image perdue en une minute", L"%d Bild in der letzten Minute verloren", L"إطارات مفقودة في آخر دقيقة: %d"},
	{L"%d frames lost in the last minute", L"%d images perdues en une minute", L"%d Bilder in der letzten Minute verloren", L"إطارات مفقودة في آخر دقيقة: %d"},
	{L"No frames lost in the last minute", L"Aucune image perdue en une minute", L"Kein Bild in der letzten Minute verloren", L"لم يُفقد أي إطار في آخر دقيقة"},
	{L"%.0f frames a second, not %.0f", L"%.0f images par seconde au lieu de %.0f", L"%.0f Bilder pro Sekunde statt %.0f", L"%.0f إطارًا في الثانية بدلًا من %.0f"},
	{L"A lower bitrate should steady it", L"Un débit plus bas devrait aider", L"Eine niedrigere Bitrate sollte helfen", L"خفض معدل البت قد يساعد"},
	{L"Frame rate", L"Images/s", L"Bildrate", L"معدل الإطارات"},
	{L"Delay", L"Délai", L"Verzögerung", L"التأخير"},
	{L"Bitrate", L"Débit", L"Bitrate", L"معدل البت"},
	{L"Frames lost", L"Images perdues", L"Verlorene Bilder", L"الإطارات المفقودة"},
	{L"in a minute", L"en une minute", L"in einer Minute", L"في دقيقة"},
	// The settings
	{L"Volume", L"Volume", L"Lautstärke", L"مستوى الصوت"},
	{L"Sharpness", L"Netteté", L"Schärfe", L"الحدة"},
	{L"Strongest", L"La plus forte", L"Am stärksten", L"الأقوى"},
	{L"Strong", L"Forte", L"Stark", L"قوية"},
	{L"Medium", L"Moyenne", L"Mittel", L"متوسطة"},
	{L"Light", L"Légère", L"Leicht", L"خفيفة"},
	{L"Lighter", L"Plus légère", L"Leichter", L"أخف"},
	{L"Lightest", L"La plus légère", L"Am leichtesten", L"الأخف"},
	{L"Off in Settings", L"Désactivé", L"Ausgeschaltet", L"متوقف في الإعدادات"},
	{L"Bitrate limit", L"Débit maximal", L"Bitrate-Grenze", L"حد معدل البت"},
	{L"%d to %d Mbps", L"%d à %d Mbps", L"%d auf %d Mbps", L"من %d إلى \u200E%d Mbps"},
	{L"Picture", L"Image", L"Bild", L"الصورة"},
	{L"2K upscaled, %d", L"2K agrandi, %d", L"2K skaliert, %d", L"2K مكبّرة، %d"},
	{L"%dp, %d", L"%dp, %d", L"%dp, %d", L"%dp، %d"},
	{L"Reconnect to apply", L"Reconnexion requise", L"Neu verbinden nötig", L"أعد الاتصال للتطبيق"},
	// The round controls
	{L"Resume", L"Reprendre", L"Fortsetzen", L"متابعة"},
	{L"Reconnect", L"Reconnecter", L"Neu verbinden", L"إعادة الاتصال"},
	{L"Apply now", L"Appliquer", L"Anwenden", L"تطبيق الآن"},
	{L"Overlay", L"Infos à l'écran", L"Einblendung", L"المعلومات"},
	{L"Wi-Fi mode", L"Mode Wi-Fi", L"WLAN-Modus", L"وضع Wi-Fi"},
	{L"Recovery", L"Masquer défauts", L"Fehler verdecken", L"إخفاء العيوب"},
	{L"Full screen", L"Plein écran", L"Vollbild", L"ملء الشاشة"},
	{L"Microphone", L"Micro", L"Mikrofon", L"الميكروفون"},
	{L"Sleep timer", L"Minuterie", L"Sleeptimer", L"مؤقت النوم"},
	{L"Mark this", L"Marquer", L"Markieren", L"تعليم اللحظة"},
	{L"Sound", L"Son", L"Ton", L"الصوت"},
	{L"Quality", L"Qualité", L"Qualität", L"الجودة"},
	{L"End stream", L"Terminer", L"Stream beenden", L"إنهاء البث"},
	{L"Off", L"Non", L"Aus", L"إيقاف"},
	{L"On", L"Oui", L"Ein", L"يعمل"},
	{L"Top", L"En haut", L"Oben", L"أعلى"},
	{L"Side", L"Sur le côté", L"Seite", L"جانبًا"},
	{L"Muted", L"Coupé", L"Stumm", L"مكتوم"},
	{L"No mic found", L"Aucun micro", L"Kein Mikrofon", L"لا يوجد ميكروفون"},
	{L"%d min", L"%d min", L"%d Min.", L"%d دقيقة"},
	{L"Ends %ls", L"Fin à %ls", L"Bis %ls", L"ينتهي \u200E%ls"},
	{L"Windows' choice", L"Choix de Windows", L"Wahl von Windows", L"اختيار Windows"},
	{L"Your own", L"Personnalisée", L"Eigene", L"مخصصة"},
	{L"Balanced", L"Équilibrée", L"Ausgewogen", L"متوازنة"},
	{L"High", L"Élevée", L"Hoch", L"عالية"},
	{L"Best", L"Optimale", L"Beste", L"الأفضل"},
	{L"Busy Wi-Fi", L"Wi-Fi chargé", L"Volles WLAN", L"شبكة مزدحمة"},
	{L"Most homes", L"La plupart des maisons", L"Die meisten Wohnungen", L"معظم المنازل"},
	{L"Strong connection", L"Connexion solide", L"Starke Verbindung", L"اتصال قوي"},
	{L"Now", L"Actuelle", L"Jetzt", L"الآن"},
	{L"Up to %d Mbps", L"Jusqu'à %d Mbps", L"Bis zu %d Mbps", L"حتى \u200E%d Mbps"},
	{L"Reconnects to change it. That takes a few seconds.", L"La reconnexion prend quelques secondes.", L"Verbindet dafür neu. Das dauert ein paar Sekunden.", L"يعيد الاتصال لتغييرها. يستغرق ذلك بضع ثوانٍ."},
	// The controller's battery, and the header
	{L"Almost empty", L"Presque vide", L"Fast leer", L"شبه فارغة"},
	{L"Empty", L"Vide", L"Leer", L"فارغة"},
	{L"Low", L"Faible", L"Niedrig", L"منخفضة"},
	{L"Half", L"À moitié", L"Halb", L"نصف"},
	{L"Full", L"Pleine", L"Voll", L"ممتلئة"},
	{L"Cable", L"Câble", L"Kabel", L"كابل"},
	{L"Streaming through PSN", L"Stream par PSN", L"Stream über PSN", L"البث عبر PSN"},
	{L"Streaming on your home network", L"Stream sur votre réseau", L"Stream im Heimnetz", L"البث على شبكة المنزل"},
	// Said over the game
	{L"Controller connected", L"Manette connectée", L"Controller verbunden", L"تم توصيل وحدة التحكم"},
	{L"Controller disconnected. The game is still running.", L"Manette déconnectée. Le jeu continue.", L"Controller getrennt. Das Spiel läuft weiter.", L"انقطعت وحدة التحكم. ما زالت اللعبة تعمل."},
	{L"Sound moved to Windows' own output", L"Son basculé sur la sortie de Windows", L"Ton läuft jetzt über den Windows-Ausgang", L"انتقل الصوت إلى مخرج Windows"},
	// End stream
	{L"End the stream?", L"Terminer le stream ?", L"Stream beenden?", L"إنهاء البث؟"},
	{L"Still playing?", L"Vous jouez encore ?", L"Spielst du noch?", L"هل ما زلت تلعب؟"},
	{L"Your PS5 goes into rest mode.", L"Votre PS5 passe en mode repos.", L"Deine PS5 geht in den Ruhemodus.", L"يدخل PS5 وضع السكون."},
	{L"Your PS5 stays on.", L"Votre PS5 reste allumée.", L"Deine PS5 bleibt an.", L"يبقى PS5 مشغّلًا."},
	{L"The sleep timer ends the stream in %d second.", L"La minuterie termine le stream dans %d seconde.", L"Der Sleeptimer beendet den Stream in %d Sekunde.", L"ينهي مؤقت النوم البث بعد %d ث."},
	{L"The sleep timer ends the stream in %d seconds.", L"La minuterie termine le stream dans %d secondes.", L"Der Sleeptimer beendet den Stream in %d Sekunden.", L"ينهي مؤقت النوم البث بعد %d ث."},
	{L"%d h %d min so far. %ls", L"Déjà %d h %d min. %ls", L"Bisher %d Std. %d Min. %ls", L"حتى الآن %d س %d د. %ls"},
	{L"%d minute so far. %ls", L"Déjà %d minute. %ls", L"Bisher %d Minute. %ls", L"حتى الآن %d د. %ls"},
	{L"%d minutes so far. %ls", L"Déjà %d minutes. %ls", L"Bisher %d Minuten. %ls", L"حتى الآن %d د. %ls"},
	{L"Bitrate, the last minute", L"Débit, dernière minute", L"Bitrate, letzte Minute", L"معدل البت، آخر دقيقة"},
	{L"Keep playing", L"Continuer", L"Weiterspielen", L"متابعة اللعب"},
	{L"End and rest", L"Fin et repos", L"Ende und Ruhe", L"إنهاء وسكون"},
	// Button hints
	{L"Select", L"Choisir", L"Wählen", L"اختيار"},
	{L"Back", L"Retour", L"Zurück", L"رجوع"},
	{L"Keep", L"Garder", L"Behalten", L"إبقاء"},
	{L"Change and reconnect", L"Changer et reconnecter", L"Ändern und neu verbinden", L"تغيير وإعادة الاتصال"},
	{L"Done", L"Terminé", L"Fertig", L"تم"},
	{L"Change", L"Changer", L"Ändern", L"تغيير"},
	{L"Back to the game", L"Retour au jeu", L"Zurück zum Spiel", L"العودة إلى اللعبة"},
	{L"Lower and reconnect", L"Baisser et reconnecter", L"Senken und neu verbinden", L"خفض وإعادة الاتصال"},
	{L"Click the game to close this", L"Cliquez sur le jeu pour fermer", L"Zum Schließen auf das Spiel klicken", L"انقر على اللعبة للإغلاق"},
	// The overlay
	{L"lost", L"perdues", L"verloren", L"مفقود"},
	{L"of %.0f Mbps", L"sur %.0f Mbps", L"von %.0f Mbps", L"من \u200E%.0f Mbps"},
	{L"%.1f of %.0f Mbps", L"%.1f sur %.0f Mbps", L"%.1f von %.0f Mbps", L"%.1f من \u200E%.0f Mbps"},
	{L"%.0f ms (decode %.0f)", L"%.0f ms (décodage %.0f)", L"%.0f ms (Decoder %.0f)", L"\u200E%.0f ms\u200F (فك الترميز %.0f)"},
	{L"Weak", L"Faible", L"Schwach", L"ضعيف"},
	{L"Good", L"Bonne", L"Gut", L"جيد"},
	{L"Connection", L"Connexion", L"Verbindung", L"الاتصال"},
	{L"This PC", L"Ce PC", L"Dieser PC", L"هذا الكمبيوتر"},
	{L"Lost, dropped", L"Perdues, sautées", L"Verloren, verworfen", L"مفقودة، متروكة"},
	{L"Drawing", L"Affichage", L"Zeichnen", L"الرسم"},
	{L"Decoder", L"Décodeur", L"Decoder", L"فك الترميز"},
	{L"Controller", L"Manette", L"Controller", L"وحدة التحكم"},
	{L"Time", L"Heure", L"Uhrzeit", L"الوقت"},
	{L"Hardware", L"Matériel", L"Hardware", L"العتاد"},
	{L"Software", L"Logiciel", L"Software", L"البرنامج"},
	// Small things over the game
	{L"Laptop at %d%%", L"PC portable à %d %%", L"Laptop bei %d %%", L"الكمبيوتر المحمول عند %d%%"},
	{L"Battery low", L"Batterie faible", L"Akku schwach", L"البطارية منخفضة"},
	{L"Battery almost empty", L"Batterie presque vide", L"Akku fast leer", L"البطارية شبه فارغة"},
	{L"Plug it in soon", L"Branchez-le bientôt", L"Schließ ihn bald an", L"اشحنه قريبًا"},
	{L"Plug it in now", L"Branchez-le maintenant", L"Schließ ihn jetzt an", L"اشحنه الآن"},
	{L"Plug your controller in soon", L"Branchez bientôt votre manette", L"Schließ den Controller bald an", L"اشحن وحدة التحكم قريبًا"},
	{L"Plug your controller in now", L"Branchez votre manette", L"Schließ den Controller jetzt an", L"اشحن وحدة التحكم الآن"},
	{L"Steady again", L"De nouveau stable", L"Wieder stabil", L"استقر الاتصال"},
	{L"The connection is weak", L"La connexion est faible", L"Die Verbindung ist schwach", L"الاتصال ضعيف"},
	{L"Hold Options for the Control Center", L"Maintenez Options : Control Center", L"Options halten: Control Center", L"اضغط Options مطولًا: Control Center"},
	{L"Hold Menu for the Control Center", L"Maintenez Menu : Control Center", L"Menü halten: Control Center", L"اضغط Menu مطولًا: Control Center"},
	{L"Volume, quality, sleep timer and End stream.", L"Volume, qualité, minuterie et fin du stream.", L"Lautstärke, Qualität, Sleeptimer, Stream beenden.", L"الصوت والجودة ومؤقت النوم وإنهاء البث."},
	{L"Or press Esc, or right-click with a mouse.", L"Ou Échap, ou un clic droit avec la souris.", L"Oder Esc drücken, oder rechtsklicken.", L"أو اضغط Esc، أو انقر بزر الفأرة الأيمن."},
	{L"Your PS5 is hiding this", L"Votre PS5 cache cette image", L"Deine PS5 verbirgt das", L"يخفي PS5 هذا المحتوى"},
	{L"It doesn't share cloud games", L"Elle ne partage pas les jeux en cloud", L"Cloud-Spiele und manche", L"لا يشارك الألعاب السحابية"},
	{L"and some video apps.", L"ni certaines applis vidéo.", L"Video-Apps teilt sie nicht.", L"وبعض تطبيقات الفيديو."},
	{L"Press the PS button to leave it", L"Touche PS pour en sortir", L"PS-Taste drücken zum Verlassen", L"اضغط زر PS للخروج منه"},
	{L"Press the Xbox button to leave it", L"Touche Xbox pour en sortir", L"Xbox-Taste drücken zum Verlassen", L"اضغط زر Xbox للخروج منه"},
	{L"Press the Home button to leave it", L"Touche Home pour en sortir", L"Home-Taste drücken zum Verlassen", L"اضغط زر Home للخروج منه"},
	// Notes at the bottom of the game (the engine's and PSRelay's own)
	{L"Marked. You'll find it on this stream's graph.", L"Marqué. Vous le retrouverez sur le graphique de ce stream.", L"Markiert. Du findest es im Diagramm dieses Streams.", L"تم التعليم. ستجده على الرسم البياني لهذا البث."},
	{L"Your PS5 can be shown again.", L"Votre PS5 peut de nouveau être affichée.", L"Deine PS5 kann wieder gezeigt werden.", L"يمكن عرض PS5 مرة أخرى."},
	{L"Picture quality dropped after a network hiccup: your PS5 is sending less than before. Open the Control Center and choose Reconnect to restore it.",
		L"Le réseau a eu un raté et votre PS5 envoie moins qu'avant. Ouvrez le Control Center et choisissez Reconnecter.",
		L"Nach einer Netzstörung sendet deine PS5 weniger als vorher. Öffne das Control Center und wähle Neu verbinden.",
		L"انخفضت جودة الصورة بعد خلل في الشبكة. افتح Control Center واختر إعادة الاتصال لاستعادتها."},
};

// `en` in the player's language.
static const wchar_t *cc_tr(const wchar_t *en)
{
	if(cc_lang != CC_EN)
		for(size_t i = 0; i < sizeof(cc_words) / sizeof(cc_words[0]); i++)
			if(!wcscmp(en, cc_words[i][CC_EN]))
				return cc_words[i][cc_lang];
	return en;
}

// Has it a letter that is read from right to left?
__attribute__((unused)) static bool cc_rtl_text(const wchar_t *t)
{
	for(; *t; t++)
		if(*t >= 0x0600 && *t <= 0x06FF)
			return true;
	return false;
}

#endif
