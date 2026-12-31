// v2.40: the menus' words in French, German and Arabic, one phrase a line:
// English|French|German|Arabic. lang.js looks them up as they appear on screen,
// so a phrase must match the page's English exactly. {} stands for any text (a
// name, another phrase), or {1}, {2} when the order changes. Numbers match any
// number, and must be the same ones in every language. A new language is a new column.
window.WORDS = `
Settings|Paramètres|Einstellungen|الإعدادات
Picture|Image|Bild|الصورة
Smoothness|Fluidité|Flüssigkeit|السلاسة
Controller and sound|Manette et son|Controller und Ton|وحدة التحكم والصوت
Off|Non|Aus|إيقاف
On|Oui|Ein|يعمل
On\u200b|Allumée|Eingeschaltet|يعمل
At home|À la maison|Zu Hause|في المنزل
Switch|Basculer|Wechseln|تبديل
Custom|Personnalisé|Eigene|مخصص
Auto|Auto|Auto|تلقائي
Automatic|Automatique|Automatisch|تلقائي
Quality|Qualité|Qualität|الجودة
Balanced|Équilibré|Ausgewogen|متوازن
High|Élevée|Hoch|عالية
Best|Optimale|Beste|الأفضل
Steady on busy Wi-Fi or a slower PC: 1080p at up to 25 Mbps, plain sharpening.|Stable sur un Wi-Fi chargé ou un PC plus lent : 1080p jusqu'à 25 Mbps, netteté simple.|Stabil bei vollem WLAN oder langsamerem PC: 1080p mit bis zu 25 Mbps, einfache Schärfung.|ثابت على شبكة Wi-Fi مزدحمة أو كمبيوتر أبطأ: 1080p حتى 25 Mbps مع توضيح بسيط.
Sharp 1080p at up to 40 Mbps, stepping down by itself on a weak link. Right for most homes and PSN.|1080p net jusqu'à 40 Mbps, qui baisse tout seul si la connexion est faible. Convient à la plupart des maisons et à PSN.|Scharfes 1080p mit bis zu 40 Mbps, geht bei schwacher Verbindung von selbst herunter. Passt für die meisten Wohnungen und PSN.|صورة 1080p حادة حتى 40 Mbps، وتنخفض وحدها عند ضعف الاتصال. مناسبة لمعظم المنازل ولـ PSN.
The most detail: up to 80 Mbps with FSR upscaling. Needs a strong connection; auto bitrate steps down if it can't carry it.|Le plus de détails : jusqu'à 80 Mbps avec agrandissement FSR. Demande une connexion solide ; le débit baisse tout seul si elle ne suit pas.|Die meisten Details: bis zu 80 Mbps mit FSR-Hochskalierung. Braucht eine starke Verbindung; die Bitrate sinkt von selbst, wenn sie nicht reicht.|أكبر قدر من التفاصيل: حتى 80 Mbps مع تكبير FSR. يحتاج إلى اتصال قوي، وينخفض معدل البت وحده إن لم يتحمله.
Your own mix, set under More picture settings. Try a preset: Custom brings your mix back.|Votre propre mélange, défini dans Plus de paramètres d'image. Essayez un préréglage : Personnalisé ramène le vôtre.|Deine eigene Mischung aus Weitere Bildeinstellungen. Probiere eine Vorgabe: Eigene bringt deine Mischung zurück.|مزيجك الخاص من «المزيد من إعدادات الصورة». جرّب أي خيار جاهز، و«مخصص» يعيد مزيجك.
Your own mix, set under More connection settings. Try a mode: Custom brings your mix back.|Votre propre mélange, défini dans Plus de paramètres de connexion. Essayez un mode : Personnalisé ramène le vôtre.|Deine eigene Mischung aus Weitere Verbindungseinstellungen. Probiere einen Modus: Eigene bringt deine Mischung zurück.|مزيجك الخاص من «المزيد من إعدادات الاتصال». جرّب أي وضع، و«مخصص» يعيد مزيجك.
Busy Wi-Fi|Wi-Fi chargé|Volles WLAN|شبكة مزدحمة
Most homes|La plupart des maisons|Die meisten Wohnungen|معظم المنازل
Strong connection|Connexion solide|Starke Verbindung|اتصال قوي
Up to 18 GB an hour|Jusqu'à 18 Go par heure|Bis zu 18 GB pro Stunde|حتى 18 GB في الساعة
Up to 40 Mbps|Jusqu'à 40 Mbps|Bis zu 40 Mbps|حتى 40 Mbps
Sharpness|Netteté|Schärfe|الحدة
Stronger shows more detail, but also more compression blocks in busy scenes. Uses FSR.|Plus fort montre plus de détails, mais aussi plus de blocs de compression dans les scènes chargées. Utilise FSR.|Stärker zeigt mehr Details, aber auch mehr Kompressionsblöcke in vollen Szenen. Nutzt FSR.|الأقوى يظهر تفاصيل أكثر، لكن أيضًا مربعات ضغط أكثر في المشاهد المزدحمة. يستخدم FSR.
Strongest|La plus forte|Am stärksten|الأقوى
Strong (AMD default)|Forte (paramètre AMD)|Stark (AMD-Standard)|قوية (إعداد AMD)
Medium|Moyenne|Mittel|متوسطة
Light|Légère|Leicht|خفيفة
Lighter|Plus légère|Leichter|أخف
Lightest|La plus légère|Am leichtesten|الأخف
Brighter highlights and deeper colour, on a TV that shows HDR.|Des lumières plus vives et des couleurs plus profondes, sur une TV HDR.|Hellere Lichter und tiefere Farben auf einem HDR-Fernseher.|إضاءة أكثر سطوعًا وألوان أعمق على تلفزيون يدعم HDR.
On sends HDR when Windows' Use HDR is on for your screen, and asks the PS5 for normal colour when it isn't. 10-bit always asks for HDR either way: more detail in dark scenes, a little less punch on a normal screen.|Oui envoie du HDR quand Utiliser HDR est activé dans Windows pour votre écran, et demande des couleurs normales sinon. 10 bits demande toujours du HDR : plus de détails dans les scènes sombres, un peu moins d'éclat sur un écran normal.|Ein sendet HDR, wenn in Windows HDR verwenden für deinen Bildschirm an ist, sonst normale Farben. 10 Bit verlangt immer HDR: mehr Details in dunklen Szenen, etwas weniger Kraft auf einem normalen Bildschirm.|التشغيل يرسل HDR عندما يكون «استخدام HDR» مفعّلًا لشاشتك في Windows، ويطلب ألوانًا عادية من PS5 إن لم يكن. خيار 10 بت يطلب HDR دائمًا: تفاصيل أكثر في المشاهد المظلمة وحيوية أقل قليلًا على شاشة عادية.
10-bit always|Toujours 10 bits|Immer 10 Bit|10 بت دائمًا
Colour|Couleur|Farbe|اللون
Accurate|Fidèle|Genau|دقيقة
Vivid|Vive|Kräftig|حيوية
Accurate is exactly what the PS5 sends. Vivid adds a little colour and contrast.|Fidèle montre exactement ce que la PS5 envoie. Vive ajoute un peu de couleur et de contraste.|Genau zeigt exakt, was die PS5 sendet. Kräftig gibt etwas Farbe und Kontrast dazu.|«دقيقة» هي تمامًا ما ترسله PS5. «حيوية» تضيف قليلًا من اللون والتباين.
Shape|Format|Format|الشكل
Fit|Ajuster|Einpassen|ملاءمة
Stretch|Étirer|Strecken|تمديد
Fit keeps the true shape, and shows 1080p pixel for pixel on a screen only a little larger (sharpest). Stretch fills the whole screen: a little too tall and softer on a 16:10 laptop.|Ajuster garde le vrai format et montre le 1080p pixel pour pixel sur un écran à peine plus grand (le plus net). Étirer remplit l'écran : un peu trop haut et plus doux sur un portable 16:10.|Einpassen behält das echte Format und zeigt 1080p Pixel für Pixel auf einem nur wenig größeren Bildschirm (am schärfsten). Strecken füllt alles: etwas zu hoch und weicher auf einem 16:10-Laptop.|«ملاءمة» تحافظ على الشكل الحقيقي وتعرض 1080p بكسلًا مقابل بكسل على شاشة أكبر قليلًا (الأكثر حدة). «تمديد» يملأ الشاشة كلها: أطول قليلًا وأنعم على كمبيوتر محمول 16:10.
Fit keeps the true shape. Stretch fills the whole screen.|Ajuster garde le vrai format. Étirer remplit tout l'écran.|Einpassen behält das echte Format. Strecken füllt den ganzen Bildschirm.|«ملاءمة» تحافظ على الشكل الحقيقي. «تمديد» يملأ الشاشة كلها.
Test this PC and connection|Tester ce PC et la connexion|Diesen PC und die Verbindung testen|اختبار هذا الكمبيوتر والاتصال
Tests your graphics chip and your connection to the PS5, then suggests settings. You choose whether to use them.|Teste votre puce graphique et votre connexion à la PS5, puis propose des paramètres. Vous choisissez de les utiliser ou non.|Testet deinen Grafikchip und die Verbindung zur PS5 und schlägt dann Einstellungen vor. Du entscheidest, ob du sie nimmst.|يختبر شريحة الرسوميات واتصالك بـ PS5، ثم يقترح إعدادات. أنت تختار استخدامها أم لا.
Check now|Tester|Testen|اختبر الآن
More picture settings|Plus de paramètres d'image|Weitere Bildeinstellungen|المزيد من إعدادات الصورة
Resolution, bitrate, scaling, the video format and the decoder, one by one.|Résolution, débit, mise à l'échelle, format vidéo et décodeur, un par un.|Auflösung, Bitrate, Skalierung, Videoformat und Decoder, einzeln.|الدقة ومعدل البت والتكبير وصيغة الفيديو وفك الترميز، واحدًا واحدًا.
Video format|Format vidéo|Videoformat|صيغة الفيديو
HEVC looks sharper at the same bitrate, and HDR needs it. H.264 is for older graphics chips.|HEVC est plus net au même débit, et le HDR en a besoin. H.264 est pour les puces graphiques plus anciennes.|HEVC sieht bei gleicher Bitrate schärfer aus, und HDR braucht es. H.264 ist für ältere Grafikchips.|HEVC أكثر حدة عند معدل البت نفسه، وHDR يحتاج إليه. H.264 لشرائح الرسوميات الأقدم.
Stream resolution|Résolution du stream|Stream-Auflösung|دقة البث
What the PS5 sends. 1080p is the most a PS5 streams, to any app. For a 2K picture, use Upscale to.|Ce que la PS5 envoie. 1080p est le maximum qu'une PS5 diffuse, vers n'importe quelle application. Pour une image 2K, utilisez Agrandir vers.|Was die PS5 sendet. Mehr als 1080p streamt eine PS5 an keine App. Für ein 2K-Bild nimm Hochskalieren auf.|ما ترسله PS5. أعلى ما تبثه PS5 لأي تطبيق هو 1080p. للحصول على صورة 2K استخدم «التكبير إلى».
What the PS5 sends. 1080p is the most this TV app asks for.|Ce que la PS5 envoie. 1080p est le maximum que cette application TV demande.|Was die PS5 sendet. Mehr als 1080p verlangt diese TV-App nicht.|ما ترسله PS5. أعلى ما يطلبه تطبيق التلفزيون هذا هو 1080p.
Bitrate|Débit|Bitrate|معدل البت
Bitrate (at most)|Débit (au maximum)|Bitrate (höchstens)|معدل البت (كحد أقصى)
Auto bitrate never asks for more than this. Higher is sharper: the PS5 takes up to 100 Mbps and spends it in busy scenes, if your connection carries it.|Le débit automatique ne demande jamais plus que ceci. Plus haut est plus net : la PS5 accepte jusqu'à 100 Mbps et les utilise dans les scènes chargées, si votre connexion suit.|Die automatische Bitrate verlangt nie mehr als das. Höher ist schärfer: Die PS5 nimmt bis zu 100 Mbps und nutzt sie in vollen Szenen, wenn deine Verbindung mitmacht.|معدل البت التلقائي لا يطلب أكثر من هذا. الأعلى أكثر حدة: تقبل PS5 حتى 100 Mbps وتستخدمها في المشاهد المزدحمة إذا تحمّلها اتصالك.
Higher is sharper: the PS5 takes up to 100 Mbps and spends it in busy scenes. Lower it if the picture breaks up.|Plus haut est plus net : la PS5 accepte jusqu'à 100 Mbps et les utilise dans les scènes chargées. Baissez-le si l'image se brouille.|Höher ist schärfer: Die PS5 nimmt bis zu 100 Mbps und nutzt sie in vollen Szenen. Senke sie, wenn das Bild zerfällt.|الأعلى أكثر حدة: تقبل PS5 حتى 100 Mbps وتستخدمها في المشاهد المزدحمة. اخفضه إذا تكسّرت الصورة.
Sharpening & scaling|Netteté et échelle|Schärfen und Skalieren|التوضيح والتكبير
FSR 1.0 is AMD's upscaler and sharpener: the crispest. Steps down by itself on a slow graphics chip.|FSR 1.0 est l'outil d'agrandissement et de netteté d'AMD : le plus précis. Il s'allège tout seul sur une puce graphique lente.|FSR 1.0 ist AMDs Hochskalierer und Schärfer: am klarsten. Geht auf einem langsamen Grafikchip von selbst herunter.|FSR 1.0 هو أداة AMD للتكبير والتوضيح: الأوضح. يخفّ وحده على شريحة رسوميات بطيئة.
FSR 1.0, AMD's upscaler and sharpener as on Windows, upscales to your TV's resolution. Standard leaves it to the TV box.|FSR 1.0, l'outil d'agrandissement et de netteté d'AMD comme sous Windows, agrandit à la résolution de votre TV. Standard laisse faire le boîtier TV.|FSR 1.0, AMDs Hochskalierer und Schärfer wie unter Windows, skaliert auf die Auflösung deines Fernsehers. Standard überlässt es der TV-Box.|FSR 1.0، أداة AMD للتكبير والتوضيح كما في Windows، يكبّر إلى دقة تلفزيونك. «قياسي» يترك ذلك لجهاز التلفزيون.
Sharp|Net|Scharf|حاد
Enhanced|Amélioré|Verbessert|محسّن
Standard|Standard|Standard|قياسي
Upscale to|Agrandir vers|Hochskalieren auf|التكبير إلى
Upscales the PS5's 1080p to 2K with FSR, never larger than your screen: on a smaller screen it upscales to the screen's size, the most it can show. Steps down by itself if your graphics chip can't keep up.|Agrandit le 1080p de la PS5 en 2K avec FSR, jamais au-delà de votre écran : sur un écran plus petit, il agrandit à sa taille, le maximum affichable. S'allège tout seul si la puce graphique ne suit pas.|Skaliert das 1080p der PS5 mit FSR auf 2K, nie größer als dein Bildschirm: Auf einem kleineren wird es dessen Größe, mehr kann er nicht zeigen. Geht von selbst herunter, wenn der Grafikchip nicht mitkommt.|يكبّر صورة PS5 من 1080p إلى 2K باستخدام FSR، ولا يتجاوز حجم شاشتك أبدًا: على شاشة أصغر يكبّر إلى حجمها، وهو أقصى ما تعرضه. يخفّ وحده إذا لم تستطع شريحة الرسوميات مجاراته.
Screen|Écran|Bildschirm|الشاشة
The size FSR builds the picture at, never larger than your TV.|La taille à laquelle FSR construit l'image, jamais au-delà de votre TV.|Die Größe, in der FSR das Bild aufbaut, nie größer als dein Fernseher.|الحجم الذي يبني به FSR الصورة، ولا يتجاوز تلفزيونك أبدًا.
FSR grain filter|Filtre de grain FSR|FSR-Kornfilter|مرشّح الحبيبات في FSR
On keeps grain and compression noise soft. Off sharpens everything.|Oui garde le grain et le bruit de compression doux. Non rend tout plus net.|Ein hält Korn und Kompressionsrauschen weich. Aus schärft alles.|التشغيل يبقي الحبيبات وضجيج الضغط ناعمين. الإيقاف يوضّح كل شيء.
Video decoder|Décodeur vidéo|Video-Decoder|فك ترميز الفيديو
Hardware decodes on the graphics chip with Vulkan Video, straight into the picture with no extra copy. Software is a last resort for driver problems.|Matériel décode sur la puce graphique avec Vulkan Video, directement dans l'image sans copie en plus. Logiciel est un dernier recours en cas de problème de pilote.|Hardware decodiert mit Vulkan Video auf dem Grafikchip, direkt ins Bild ohne extra Kopie. Software ist der letzte Ausweg bei Treiberproblemen.|«العتاد» يفك الترميز على شريحة الرسوميات عبر Vulkan Video مباشرة إلى الصورة دون نسخ إضافي. «البرنامج» حل أخير عند مشاكل التعريف.
Hardware|Matériel|Hardware|العتاد
Software|Logiciel|Software|البرنامج
Feel|Sensation|Spielgefühl|الإحساس
Quick response|Réponse rapide|Schnelle Reaktion|استجابة سريعة
Quickest response|Réponse la plus rapide|Schnellste Reaktion|أسرع استجابة
Quickest|Le plus rapide|Am schnellsten|الأسرع
Steady picture|Image stable|Ruhiges Bild|صورة ثابتة
Smoothest|Le plus fluide|Am flüssigsten|الأكثر سلاسة
Lowest lag|Latence minimale|Geringste Verzögerung|أقل تأخير
Shooters|Tirs|Shooter|ألعاب التصويب
Most games|La plupart des jeux|Die meisten Spiele|معظم الألعاب
Slower games|Jeux plus lents|Ruhigere Spiele|الألعاب الأبطأ
Each frame the moment it's ready: about 20 ms sooner than Most games, but fast motion can tear. For shooters and fighting games.|Chaque image dès qu'elle est prête : environ 20 ms plus tôt que La plupart des jeux, mais les mouvements rapides peuvent se déchirer. Pour les jeux de tir et de combat.|Jedes Bild, sobald es fertig ist: etwa 20 ms früher als „Die meisten Spiele“, aber schnelle Bewegung kann reißen. Für Shooter und Kampfspiele.|كل إطار لحظة جهوزه: أسرع بنحو 20 مللي ثانية من «معظم الألعاب»، لكن الحركة السريعة قد تتمزق. لألعاب التصويب والقتال.
No tearing, a steady rhythm on an uneven network, glitches hidden. Right for most games.|Pas de déchirure, un rythme stable sur un réseau irrégulier, défauts masqués. Convient à la plupart des jeux.|Kein Reißen, ein ruhiger Takt bei ungleichmäßigem Netz, Fehler verdeckt. Passt für die meisten Spiele.|دون تمزق، بإيقاع ثابت على شبكة غير مستقرة، مع إخفاء العيوب. مناسب لمعظم الألعاب.
Adds frame generation (30 fps moves like 60) and stronger glitch hiding, for slower games. About 17 ms more lag at 30 fps.|Ajoute la génération d'images (30 fps bouge comme 60) et masque mieux les défauts, pour les jeux plus lents. Environ 17 ms de latence en plus à 30 fps.|Mit Bilderzeugung (30 fps bewegen sich wie 60) und stärkerem Verdecken von Fehlern, für ruhigere Spiele. Etwa 17 ms mehr Verzögerung bei 30 fps.|يضيف توليد الإطارات (30 إطارًا تتحرك مثل 60) وإخفاء أقوى للعيوب، للألعاب الأبطأ. تأخير إضافي نحو 17 مللي ثانية عند 30 إطارًا.
Frame rate|Fréquence d'images|Bildrate|معدل الإطارات
60 for smooth motion. 30 gives each frame twice the data at the same bitrate: clearer in motion, less smooth|60 pour un mouvement fluide. 30 donne deux fois plus de données à chaque image au même débit : plus clair en mouvement, moins fluide|60 für flüssige Bewegung. 30 gibt jedem Bild bei gleicher Bitrate doppelt so viele Daten: klarer in Bewegung, weniger flüssig|60 لحركة سلسة. 30 يعطي كل إطار ضعف البيانات عند معدل البت نفسه: أوضح أثناء الحركة وأقل سلاسة
Lower bitrate by itself|Baisser le débit tout seul|Bitrate von selbst senken|خفض معدل البت تلقائيًا
Learns the highest bitrate your connection holds, per PS5, at home and through PSN: a drop steps it down 5 Mbps for the reconnect, long clean streams step it back up. Never above the Bitrate setting, never below 15.|Apprend le débit le plus haut que votre connexion tient, par PS5, à la maison et via PSN : une coupure le baisse de 5 Mbps à la reconnexion, de longs streams sans problème le remontent. Jamais au-dessus du paramètre Débit, jamais sous 15.|Lernt die höchste Bitrate, die deine Verbindung hält, je PS5, zu Hause und über PSN: Ein Abbruch senkt sie beim Wiederverbinden um 5 Mbps, lange saubere Streams heben sie wieder. Nie über der Einstellung Bitrate, nie unter 15.|يتعلم أعلى معدل بت يتحمله اتصالك، لكل PS5، في المنزل وعبر PSN: الانقطاع يخفضه 5 Mbps عند إعادة الاتصال، والبث الطويل النظيف يرفعه من جديد. لا يتجاوز إعداد معدل البت أبدًا ولا ينزل عن 15.
Pause Wi-Fi scans|Suspendre les recherches Wi-Fi|WLAN-Suche anhalten|إيقاف فحص Wi-Fi مؤقتًا
While you stream, Windows stops scanning for other networks in the background (each scan briefly takes the adapter off your network: a hitch about once a minute) and puts the adapter in media-streaming mode. Undone automatically when the stream ends. No effect on a cable.|Pendant le stream, Windows cesse de chercher d'autres réseaux en arrière-plan (chaque recherche quitte un instant votre réseau : un accroc environ une fois par minute) et met l'adaptateur en mode streaming. Annulé tout seul à la fin du stream. Sans effet avec un câble.|Während du streamst, sucht Windows im Hintergrund nicht nach anderen Netzen (jede Suche verlässt kurz dein Netz: etwa einmal pro Minute ein Ruckler) und schaltet den Adapter in den Streaming-Modus. Endet von selbst mit dem Stream. Ohne Wirkung am Kabel.|أثناء البث يتوقف Windows عن البحث عن شبكات أخرى في الخلفية (كل بحث يترك شبكتك لحظة: تعثر مرة كل دقيقة تقريبًا) ويضع المحوّل في وضع بث الوسائط. يعود كل شيء تلقائيًا عند انتهاء البث. لا أثر له مع الكابل.
Reconnect by itself|Se reconnecter tout seul|Von selbst wiederverbinden|إعادة الاتصال تلقائيًا
Within two minutes, before PSRelay stops trying.|En deux minutes, avant que PSRelay cesse d'essayer.|Innerhalb von zwei Minuten, bevor PSRelay aufgibt.|خلال دقيقتين، قبل أن يتوقف PSRelay عن المحاولة.
3 tries|3 essais|3 Versuche|3 محاولات
1 try|1 essai|1 Versuch|محاولة 1
3 tries left|3 essais restants|noch 3 Versuche|بقيت 3 محاولات
Overlay|Infos à l'écran|Einblendung|المعلومات على الشاشة
Live numbers over the game: tick the ones you want, and choose where they sit and how big they are.|Des chiffres en direct sur le jeu : cochez ceux que vous voulez, puis choisissez leur place et leur taille.|Live-Werte über dem Spiel: Hake an, was du willst, und wähle Platz und Größe.|أرقام مباشرة فوق اللعبة: اختر ما تريده منها ومكانها وحجمها.
Live numbers over the game. In a stream, Overlay in the Control Center switches it.|Des chiffres en direct sur le jeu. Pendant un stream, Overlay dans le Control Center les affiche ou les cache.|Live-Werte über dem Spiel. Im Stream schaltet Overlay im Control Center sie um.|أرقام مباشرة فوق اللعبة. أثناء البث يبدّلها زر Overlay في Control Center.
Live numbers over the game|Des chiffres en direct sur le jeu|Live-Werte über dem Spiel|أرقام مباشرة فوق اللعبة
Control Center buttons|Boutons du Control Center|Tasten im Control Center|أزرار Control Center
Choose five of its eight round buttons and their order: quality, sleep timer, mark this moment, sound output and more.|Choisissez cinq de ses huit boutons ronds et leur ordre : qualité, minuterie, marquer ce moment, sortie du son et plus.|Wähle fünf der acht runden Tasten und ihre Reihenfolge: Qualität, Sleeptimer, Moment markieren, Tonausgabe und mehr.|اختر خمسة من أزراره الثمانية الدائرية وترتيبها: الجودة ومؤقت النوم وتعليم اللحظة ومخرج الصوت وغيرها.
Recovery|Masquage des défauts|Fehler verdecken|إخفاء العيوب
Strong|Fort|Stark|قوي
Hides glitches: keeps the last good picture for a moment after a loss, instead of showing smears.|Masque les défauts : garde un instant la dernière bonne image après une perte, au lieu de montrer des traînées.|Verdeckt Fehler: hält nach einem Verlust kurz das letzte gute Bild, statt Schlieren zu zeigen.|يخفي العيوب: يبقي آخر صورة سليمة لحظة بعد الفقد بدل إظهار التشوهات.
Hides glitches: keeps the last good picture while frames are damaged, instead of showing smears.|Masque les défauts : garde la dernière bonne image tant que les images sont abîmées, au lieu de montrer des traînées.|Verdeckt Fehler: hält das letzte gute Bild, solange Bilder beschädigt sind, statt Schlieren zu zeigen.|يخفي العيوب: يبقي آخر صورة سليمة ما دامت الإطارات تالفة بدل إظهار التشوهات.
More connection settings|Plus de paramètres de connexion|Weitere Verbindungseinstellungen|المزيد من إعدادات الاتصال
Glitch hiding, steadier motion, waiting times and packet size, one by one. The defaults suit most networks.|Masquage des défauts, mouvement plus stable, délais et taille des paquets, un par un. Les valeurs d'origine conviennent à la plupart des réseaux.|Fehler verbergen, ruhigere Bewegung, Wartezeiten und Paketgröße, einzeln. Die Standardwerte passen für die meisten Netze.|إخفاء العيوب وحركة أكثر ثباتًا ومدد الانتظار وحجم الحزم، كل على حدة. القيم الأصلية تناسب معظم الشبكات.
On shows each frame the moment it's ready (about 20 ms sooner here) but can tear in fast motion.|Oui montre chaque image dès qu'elle est prête (environ 20 ms plus tôt ici) mais les mouvements rapides peuvent se déchirer.|Ein zeigt jedes Bild, sobald es fertig ist (hier etwa 20 ms früher), aber schnelle Bewegung kann reißen.|التشغيل يعرض كل إطار لحظة جهوزه (أسرع بنحو 20 مللي ثانية هنا) لكن الحركة السريعة قد تتمزق.
Newest picture first|Image la plus récente d'abord|Neuestes Bild zuerst|أحدث صورة أولًا
Shows the PS5's newest picture at each screen refresh, instead of each one waiting its turn. A few milliseconds sooner at 60 fps with no tearing, but motion can skip a little. Needs a recent graphics driver, and turns itself off for the stream if motion gets uneven. Not used with Lowest lag.|Montre l'image la plus récente de la PS5 à chaque rafraîchissement de l'écran, au lieu de laisser chacune attendre son tour. Quelques millisecondes plus tôt à 60 fps, sans déchirure, mais le mouvement peut sauter un peu. Demande un pilote graphique récent, et se désactive pour le stream si le mouvement devient irrégulier. Pas utilisé avec Latence minimale.|Zeigt bei jeder Bildschirmaktualisierung das neueste Bild der PS5, statt jedes warten zu lassen, bis es dran ist. Bei 60 fps ein paar Millisekunden früher und ohne Reißen, aber die Bewegung kann leicht springen. Braucht einen aktuellen Grafiktreiber und schaltet sich für den Stream ab, wenn die Bewegung ungleichmäßig wird. Nicht mit Geringste Verzögerung.|يعرض أحدث صورة من PS5 عند كل تحديث للشاشة، بدل أن تنتظر كل صورة دورها. أسرع ببضع مللي ثوانٍ عند 60 إطارًا ودون تمزق، لكن الحركة قد تقفز قليلًا. يحتاج إلى برنامج تشغيل رسوميات حديث، ويتوقف لهذا البث إذا أصبحت الحركة غير منتظمة. لا يُستخدم مع أقل تأخير.
Even out the picture|Image plus régulière|Bild gleichmäßiger machen|جعل الصورة أكثر انتظامًا
Holds each frame a moment when the network is uneven, so motion stays steady. Not used with Lowest lag. Also called frame pacing.|Retient chaque image un instant quand le réseau est irrégulier, pour un mouvement stable. Pas utilisé avec Latence minimale. Aussi appelé rythme des images (frame pacing).|Hält jedes Bild kurz zurück, wenn das Netz ungleichmäßig ist, damit Bewegungen ruhig bleiben. Nicht mit Geringste Verzögerung. Auch Frame Pacing genannt.|يؤخر كل إطار لحظة عندما تكون الشبكة غير منتظمة لتبقى الحركة ثابتة. لا يُستخدم مع أقل تأخير. يُعرف أيضًا بـ frame pacing.
Frame generation|Génération d'images|Bilderzeugung|توليد الإطارات
Shows a blended picture between the PS5's frames, so 30 fps moves like 60 on a 60 Hz screen. Each frame shows half a frame later (about 17 ms at 30 fps), and fast motion can look a little doubled. Needs a screen at least twice the frame rate.|Montre une image mélangée entre celles de la PS5 : 30 fps bouge comme 60 sur un écran 60 Hz. Chaque image arrive une demi-image plus tard (environ 17 ms à 30 fps), et les mouvements rapides peuvent paraître un peu doublés. Demande un écran au moins deux fois plus rapide.|Zeigt ein gemischtes Bild zwischen denen der PS5, so bewegen sich 30 fps wie 60 auf einem 60-Hz-Bildschirm. Jedes Bild kommt ein halbes Bild später (etwa 17 ms bei 30 fps), und schnelle Bewegung kann leicht doppelt wirken. Braucht einen mindestens doppelt so schnellen Bildschirm.|يعرض صورة ممزوجة بين إطارات PS5، فتتحرك 30 مثل 60 على شاشة 60 هرتز. يتأخر كل إطار نصف إطار (نحو 17 مللي ثانية عند 30)، وقد تبدو الحركة السريعة مزدوجة قليلًا. يحتاج إلى شاشة أسرع بمرتين على الأقل.
Reconnect after a freeze|Reconnecter après un blocage|Nach Standbild neu verbinden|إعادة الاتصال بعد تجمد الصورة
How long the picture may stay frozen, with no video arriving, before PSRelay reconnects. Also called stall detection.|Combien de temps l'image peut rester figée, sans vidéo, avant que PSRelay se reconnecte. Aussi appelé détection de blocage.|Wie lange das Bild ohne Video stehen darf, bevor PSRelay neu verbindet. Auch Stillstandserkennung genannt.|مدة بقاء الصورة متجمدة دون وصول فيديو قبل أن يعيد PSRelay الاتصال. يُعرف أيضًا بكشف التوقف.
Connection timeout|Délai de connexion|Wartezeit beim Verbinden|مهلة الاتصال
How long to wait for the PS5 to start streaming (waking from rest takes longer).|Combien de temps attendre que la PS5 commence à diffuser (la réveiller prend plus longtemps).|Wie lange auf den Stream gewartet wird (Aufwecken dauert länger).|مدة انتظار بدء البث من PS5 (الإيقاظ من السكون يستغرق وقتًا أطول).
Packet size|Taille des paquets|Paketgröße|حجم الحزم
Lower it (to 1450, say) if a router or VPN breaks up large packets. Windows asks for permission, and it goes back when the PC restarts. Also called network MTU.|Baissez-la (à 1450, par exemple) si un routeur ou un VPN découpe les gros paquets. Windows demande l'autorisation, et elle revient au redémarrage du PC. Aussi appelée MTU du réseau.|Senke sie (etwa auf 1450), wenn ein Router oder VPN große Pakete zerlegt. Windows fragt um Erlaubnis, und nach einem Neustart gilt wieder der alte Wert. Auch Netzwerk-MTU genannt.|خفّضه (إلى 1450 مثلًا) إذا كان جهاز التوجيه أو VPN يقسّم الحزم الكبيرة. يطلب Windows الإذن، ويعود الحجم عند إعادة تشغيل الكمبيوتر. يُعرف أيضًا بـ MTU.
Priority boost|Priorité renforcée|Höhere Priorität|رفع الأولوية
Game priority for the stream's threads. Leave on unless another program misbehaves.|Priorité de jeu pour le stream. Laissez activé sauf si un autre programme se comporte mal.|Spiele-Priorität für den Stream. Anlassen, außer ein anderes Programm macht Probleme.|أولوية الألعاب لعمل البث. اتركه مفعّلًا إلا إذا تعثّر برنامج آخر.
When PSRelay starts|Au démarrage de PSRelay|Wenn PSRelay startet|عند بدء PSRelay
Connect: wakes the PS5 you played last from rest mode and starts the stream, like pressing Connect yourself. You get 5 seconds to cancel.|Connecter : réveille la dernière PS5 utilisée et lance le stream, comme si vous appuyiez sur Connecter. Vous avez 5 secondes pour annuler.|Verbinden: weckt die zuletzt genutzte PS5 und startet den Stream, als hättest du selbst Verbinden gedrückt. Du hast 5 Sekunden, um abzubrechen.|«اتصال»: يوقظ آخر PS5 لعبت عليه ويبدأ البث كأنك ضغطت «اتصال» بنفسك. لديك 5 ثوانٍ للإلغاء.
Stay on home|Rester à l'accueil|Auf der Startseite bleiben|البقاء في الرئيسية
Connect|Connecter|Verbinden|اتصال
Full screen|Plein écran|Vollbild|ملء الشاشة
Leave full screen|Quitter le plein écran|Vollbild verlassen|الخروج من ملء الشاشة
Fill the whole screen with PSRelay, like a console. F11 switches it on a keyboard. Streams are always full screen.|PSRelay remplit tout l'écran, comme une console. F11 le change au clavier. Les streams sont toujours en plein écran.|PSRelay füllt den ganzen Bildschirm, wie eine Konsole. F11 schaltet es auf der Tastatur um. Streams sind immer im Vollbild.|يملأ PSRelay الشاشة كلها مثل جهاز ألعاب. F11 يبدّله من لوحة المفاتيح. البث دائمًا بملء الشاشة.
Settings shown|Paramètres affichés|Gezeigte Einstellungen|الإعدادات المعروضة
Simple|Simple|Einfach|بسيطة
Full|Complets|Alle|كاملة
Simple keeps the ten that matter most. Full shows every setting. Hidden ones keep the values they have.|Simple garde les dix plus importants. Complets montre tout. Les paramètres cachés gardent leur valeur.|Einfach behält die zehn wichtigsten. Alle zeigt jede Einstellung. Verborgene behalten ihren Wert.|«بسيطة» تبقي أهم عشرة. «كاملة» تعرض كل الإعدادات. المخفية تحتفظ بقيمها.
Look|Apparence|Aussehen|المظهر
Buttons, charts, the animated backgrounds' light and a tint over the dark page.|Les boutons, les graphiques, la lumière des fonds animés et une teinte sur la page sombre.|Tasten, Diagramme, das Licht der bewegten Hintergründe und ein Ton über der dunklen Seite.|الأزرار والرسوم البيانية وضوء الخلفيات المتحركة ولمسة لون على الصفحة الداكنة.
Blue|Bleu|Blau|أزرق
Teal|Turquoise|Türkis|فيروزي
Violet|Violet|Violett|بنفسجي
Rose|Rose|Rosé|وردي
Bronze|Bronze|Bronze|برونزي
Silver|Argent|Silber|فضي
Green|Vert|Grün|أخضر
Orange|Orange|Orange|برتقالي
White|Blanc|Weiß|أبيض
Background|Fond|Hintergrund|الخلفية
Drawn in your colour, and stopped while you stream. Black never moves.|Dessinés dans votre couleur et arrêtés pendant le stream. Noir ne bouge jamais.|In deiner Farbe gezeichnet und beim Streamen angehalten. Schwarz bewegt sich nie.|مرسومة بلونك وتتوقف أثناء البث. الأسود لا يتحرك أبدًا.
Reduce motion is on, so they all stand still. Turn it off in Settings, PSRelay to see them move.|Moins d'animations est activé, donc tout reste immobile. Désactivez-le dans Paramètres, PSRelay pour les voir bouger.|Weniger Bewegung ist an, darum stehen alle still. Schalte es unter Einstellungen, PSRelay aus, um sie bewegt zu sehen.|«تقليل الحركة» مفعّل، لذلك كلها ثابتة. أوقفه من الإعدادات، PSRelay لتراها تتحرك.
{}. Ten animated backgrounds, or plain black.|{}. Dix fonds animés, ou noir uni.|{}. Zehn bewegte Hintergründe oder einfach Schwarz.|{}. عشر خلفيات متحركة، أو أسود فقط.
Waves|Vagues|Wellen|أمواج
Glow|Lueur|Leuchten|التوهج
Tide|Marée|Gezeiten|المد
Shapes|Formes|Formen|أشكال
Ripples|Ondes|Ringe|تموجات
Signal|Signal|Signal|إشارة
Chip|Puce|Chip|الشريحة
Joystick|Joystick|Joystick|عصا التحكم
Coil|Bobine|Spule|الملف
Night city|Ville de nuit|Stadt bei Nacht|مدينة ليلية
Relay|Relais|Relais|المرحّل
Black|Noir|Schwarz|أسود
Night|Nuit|Nacht|ليلي
Paper|Papier|Papier|ورقي
App icon|Icône|App-Symbol|أيقونة التطبيق
The S mark in PSRelay's top bar, Settings and launch screen, and on Windows the window and taskbar icon. The PSRelay.exe file icon and the TV launcher icon stay Night.|Le S en haut de PSRelay, dans les paramètres et à l'ouverture, et sous Windows l'icône de la fenêtre et de la barre des tâches. L'icône du fichier PSRelay.exe et celle de l'accueil TV restent Nuit.|Das S oben in PSRelay, in den Einstellungen und beim Start, unter Windows auch das Symbol von Fenster und Taskleiste. Das Symbol der Datei PSRelay.exe und das auf dem TV-Startbildschirm bleiben Nacht.|حرف S في أعلى PSRelay وفي الإعدادات وشاشة البدء، وعلى Windows أيقونة النافذة وشريط المهام. أيقونة ملف PSRelay.exe وأيقونة شاشة التلفزيون تبقيان «ليلي».
Soft|Douce|Sanft|ناعم
Bright|Vive|Hell|ساطع
The light round what you're on.|La lumière autour de l'élément choisi.|Das Licht um das, was gerade gewählt ist.|الضوء حول العنصر المحدد.
Rows|Lignes|Zeilen|الصفوف
Compact|Serrées|Eng|متقاربة
Normal|Normal|Normal|عادي
Roomy|Aérées|Weit|متباعدة
Compact fits more settings on the screen. Roomy leaves more space between them.|Serrées montre plus de paramètres à l'écran. Aérées laisse plus d'espace entre eux.|Eng zeigt mehr Einstellungen auf einmal. Weit lässt mehr Platz dazwischen.|«متقاربة» تعرض إعدادات أكثر على الشاشة. «متباعدة» تترك مساحة أكبر بينها.
Dim at night|Assombrir la nuit|Nachts abdunkeln|التعتيم ليلًا
From this hour until 7 in the morning, the menus get darker and warmer. The stream's picture never changes.|De cette heure jusqu'à 7 h du matin, les menus deviennent plus sombres et plus chauds. L'image du stream ne change jamais.|Ab dieser Stunde bis 7 Uhr morgens werden die Menüs dunkler und wärmer. Das Bild des Streams ändert sich nie.|من هذه الساعة حتى 7 صباحًا تصبح القوائم أغمق وأدفأ. صورة البث لا تتغير أبدًا.
Reading|Lecture|Lesen|القراءة
Text size|Taille du texte|Schriftgröße|حجم النص
Large|Grand|Groß|كبير
Very large|Très grand|Sehr groß|كبير جدًا
Bigger words in every menu. The Control Center during a stream keeps its size.|Des mots plus grands dans tous les menus. Le Control Center pendant un stream garde sa taille.|Größere Wörter in jedem Menü. Das Control Center im Stream behält seine Größe.|كلمات أكبر في كل القوائم. يحتفظ Control Center أثناء البث بحجمه.
High contrast|Contraste élevé|Hoher Kontrast|تباين عالٍ
Brighter words, stronger edges and a plain page behind them.|Des mots plus clairs, des bords plus marqués et un fond uni derrière.|Hellere Wörter, stärkere Kanten und eine schlichte Seite dahinter.|كلمات أكثر سطوعًا وحواف أقوى وصفحة سادة خلفها.
Reduce motion|Moins d'animations|Weniger Bewegung|تقليل الحركة
On swaps slides and zooms for plain fades and keeps the background still. Off: everything moves.|Oui remplace les glissements et zooms par de simples fondus et fige le fond. Non : tout bouge.|Ein ersetzt Gleiten und Zoomen durch einfaches Überblenden und hält den Hintergrund still. Aus: alles bewegt sich.|التشغيل يستبدل الانزلاق والتكبير بتلاشٍ بسيط ويثبّت الخلفية. الإيقاف: كل شيء يتحرك.
Menu sounds|Sons des menus|Menütöne|أصوات القوائم
A soft click when you move or choose in menus. Never during a stream.|Un petit clic quand vous bougez ou choisissez dans les menus. Jamais pendant un stream.|Ein leises Klicken beim Bewegen oder Wählen in Menüs. Nie im Stream.|نقرة خفيفة عند التنقل أو الاختيار في القوائم. لا تصدر أثناء البث أبدًا.
Help and updates|Aide et mises à jour|Hilfe und Updates|المساعدة والتحديثات
Help|Aide|Hilfe|المساعدة
Blurry, stutters, feels late or won't connect: pick the picture that matches. Also what your PS5 needs, playing away from home, and recent messages.|Flou, saccades, retard ou pas de connexion : choisissez l'image qui correspond. Aussi ce qu'il faut à votre PS5, jouer hors de chez vous et les messages récents.|Unscharf, ruckelt, reagiert spät oder verbindet nicht: Wähle das passende Bild. Dazu, was deine PS5 braucht, unterwegs spielen und letzte Meldungen.|ضبابية أو تقطّع أو تأخر أو تعذر اتصال: اختر الصورة المطابقة. وأيضًا ما تحتاجه PS5 واللعب خارج المنزل والرسائل الأخيرة.
Software update|Mise à jour|Software-Update|تحديث البرنامج
You have v2.40. PSRelay checks for new versions each time it starts.|Vous avez la v2.40. PSRelay cherche les nouvelles versions à chaque démarrage.|Du hast v2.40. PSRelay sucht bei jedem Start nach neuen Versionen.|لديك الإصدار 2.40. يبحث PSRelay عن إصدارات جديدة كلما بدأ.
Update access|Accès aux mises à jour|Update-Zugang|الوصول إلى التحديثات
Only needed while PSRelay's GitHub repository is private: a read-only token lets the updater see new releases.|Nécessaire seulement tant que le dépôt GitHub de PSRelay est privé : un jeton en lecture seule permet de voir les nouvelles versions.|Nur nötig, solange PSRelays GitHub-Repository privat ist: Ein Nur-Lese-Token zeigt dem Updater neue Versionen.|مطلوب فقط ما دام مستودع PSRelay على GitHub خاصًا: رمز للقراءة فقط يتيح رؤية الإصدارات الجديدة.
Share stream logs|Partager les journaux de stream|Stream-Protokolle teilen|مشاركة سجلات البث
On: after each stream, its anonymised logs go to PSRelay's developer to find and fix problems. Off: nothing is sent, and logs waiting to be sent are deleted.|Oui : après chaque stream, ses journaux anonymisés vont au développeur de PSRelay pour trouver et corriger les problèmes. Non : rien n'est envoyé, et les journaux en attente sont supprimés.|Ein: Nach jedem Stream gehen anonymisierte Protokolle an den Entwickler von PSRelay, um Probleme zu finden und zu beheben. Aus: Nichts wird gesendet, wartende Protokolle werden gelöscht.|التشغيل: بعد كل بث تُرسل سجلاته دون هوية إلى مطوّر PSRelay لإيجاد المشاكل وإصلاحها. الإيقاف: لا يُرسل شيء وتُحذف السجلات المنتظرة.
Diagnostics report|Rapport de diagnostic|Diagnosebericht|تقرير التشخيص
Everything needed to look into a problem, in one text file: versions, your PC and network, settings, recent streams and the logs. Keys, tokens and account IDs are removed. Saved to your Desktop, ready to send.|Tout ce qu'il faut pour étudier un problème, dans un fichier texte : versions, PC et réseau, paramètres, streams récents et journaux. Les clés, jetons et identifiants de compte sont retirés. Enregistré sur votre Bureau, prêt à envoyer.|Alles, um einem Problem nachzugehen, in einer Textdatei: Versionen, PC und Netz, Einstellungen, letzte Streams und Protokolle. Schlüssel, Token und Konto-IDs werden entfernt. Auf dem Desktop gespeichert, bereit zum Senden.|كل ما يلزم لدراسة مشكلة في ملف نصي واحد: الإصدارات وكمبيوترك وشبكتك والإعدادات والبث الأخير والسجلات. تُزال المفاتيح والرموز ومعرّفات الحساب. يُحفظ على سطح المكتب جاهزًا للإرسال.
Save report|Enregistrer|Bericht speichern|حفظ التقرير
Latency test|Test de latence|Latenztest|اختبار التأخير
For measuring lag: a square in the corner of the stream lights while you hold a button, PSRelay times each press until the PS5's answer is on screen, and saves per-frame timings with the logs. Leave off to play.|Pour mesurer la latence : un carré s'allume dans le coin du stream quand vous tenez un bouton, PSRelay chronomètre chaque appui jusqu'à la réponse de la PS5 à l'écran et enregistre les temps avec les journaux. Laissez désactivé pour jouer.|Zum Messen der Verzögerung: Ein Quadrat in der Ecke leuchtet, solange du eine Taste hältst; PSRelay misst jeden Druck bis zur Antwort der PS5 auf dem Bildschirm und speichert die Zeiten in den Protokollen. Zum Spielen auslassen.|لقياس التأخير: يضيء مربع في زاوية البث ما دمت تضغط زرًا، ويقيس PSRelay كل ضغطة حتى تظهر استجابة PS5 على الشاشة ويحفظ الأزمنة مع السجلات. اتركه متوقفًا للعب.
About PSRelay|À propos de PSRelay|Über PSRelay|حول PSRelay
The version, what's new in it, and the projects PSRelay is built on.|La version, ses nouveautés et les projets sur lesquels PSRelay est construit.|Die Version, was neu ist und die Projekte, auf denen PSRelay aufbaut.|الإصدار وما الجديد فيه والمشاريع التي بُني عليها PSRelay.
Restore defaults|Paramètres d'origine|Standard wiederherstellen|استعادة الإعدادات الأصلية
Stream quality and recovery settings go back to PSRelay's defaults.|Les paramètres de qualité et de reconnexion reviennent à ceux d'origine.|Qualität und Wiederverbinden gehen zurück auf die Vorgaben von PSRelay.|تعود إعدادات الجودة وإعادة الاتصال إلى أصلها في PSRelay.
Open|Ouvrir|Öffnen|فتح
Choose|Choisir|Wählen|اختيار
Hide|Masquer|Ausblenden|إخفاء
Show|Afficher|Anzeigen|إظهار
From your next stream|Dès votre prochain stream|Ab deinem nächsten Stream|من البث القادم
Changes at once, also in the Control Center while you play|Change tout de suite, aussi dans le Control Center pendant le jeu|Ändert sich sofort, auch im Control Center beim Spielen|يتغير فورًا، وأيضًا من Control Center أثناء اللعب
Undo|Annuler|Rückgängig|تراجع
Changed|Modifié|Geändert|تم التغيير
Saved|Enregistré|Gespeichert|حُفظ
Language|Langue|Sprache|اللغة
The words in PSRelay's menus, and in the menu over your game.|Les mots des menus de PSRelay et du menu affiché sur le jeu.|Die Wörter in PSRelays Menüs und im Menü über dem Spiel.|كلمات قوائم PSRelay والقائمة التي تظهر فوق اللعبة.
Controller test|Test de la manette|Controller-Test|اختبار وحدة التحكم
Press anything and it lights up. See where the sticks rest and how far the triggers go.|Appuyez sur n'importe quoi et ça s'allume. Voyez où les sticks reposent et jusqu'où vont les gâchettes.|Drücke irgendetwas und es leuchtet. Sieh, wo die Sticks ruhen und wie weit die Trigger gehen.|اضغط أي شيء فيضيء. شاهد موضع راحة العصوين ومدى الزنادين.
Try now|Essayer|Ausprobieren|جرّب الآن
Your controllers|Vos manettes|Deine Controller|وحدات التحكم لديك
Every controller connected now, with its battery and how it's connected.|Toutes les manettes connectées, avec leur batterie et leur type de connexion.|Alle verbundenen Controller mit Akku und Verbindungsart.|كل وحدات التحكم المتصلة الآن مع بطاريتها وطريقة اتصالها.
Button mapping|Attribution des boutons|Tastenbelegung|تخصيص الأزرار
Choose a button, then press the one you want for it. Saved per controller.|Choisissez un bouton, puis appuyez sur celui que vous voulez à la place. Enregistré par manette.|Wähle eine Taste und drücke dann die gewünschte. Wird je Controller gespeichert.|اختر زرًا ثم اضغط الزر الذي تريده له. يُحفظ لكل وحدة تحكم.
Button hints|Aide des boutons|Tastenhinweise|تلميحات الأزرار
How the buttons look in the menus' hints.|L'aspect des boutons dans l'aide des menus.|Wie die Tasten in den Menühinweisen aussehen.|شكل الأزرار في تلميحات القوائم.
Outlined|Contour|Umriss|محددة
Filled|Pleins|Gefüllt|ممتلئة
Names|Noms|Namen|أسماء
Stick rest zone|Zone de repos des sticks|Ruhezone der Sticks|منطقة راحة العصا
Small stick movements up to here count as none, for a stick that drifts. The controller test shows how much yours needs. Off is most precise.|Les petits mouvements jusqu'ici ne comptent pas, pour un stick qui dérive. Le test de la manette montre ce qu'il vous faut. Non est le plus précis.|Kleine Bewegungen bis hier zählen nicht, für einen Stick, der driftet. Der Controller-Test zeigt, wie viel deiner braucht. Aus ist am genauesten.|الحركات الصغيرة حتى هذا الحد لا تُحسب، لعصا تنحرف وحدها. يبيّن اختبار وحدة التحكم ما تحتاجه. الإيقاف هو الأدق.
Motion controls|Détection de mouvement|Bewegungssteuerung|التحكم بالحركة
Sends the controller's gyro to the PS5, for games that aim or steer by tilting. Works with a DualSense, DualShock 4 or Switch Pro Controller.|Envoie le gyroscope de la manette à la PS5, pour les jeux qui visent ou dirigent en inclinant. Marche avec une DualSense, une DualShock 4 ou une manette Switch Pro.|Sendet den Bewegungssensor des Controllers an die PS5, für Spiele, die durch Neigen zielen oder lenken. Geht mit DualSense, DualShock 4 oder Switch Pro Controller.|يرسل مستشعر الحركة إلى PS5 للألعاب التي تصوّب أو توجّه بالإمالة. يعمل مع DualSense أو DualShock 4 أو Switch Pro.
DualSense features|Fonctions DualSense|DualSense-Funktionen|ميزات DualSense
With a DualSense connected when the stream starts: the game's haptics, adaptive triggers and light bar. Haptics play best over USB; over Bluetooth they become rumble. Other controllers always get plain rumble.|Avec une DualSense connectée au début du stream : le retour haptique, les gâchettes adaptatives et la barre lumineuse du jeu. Le retour haptique est meilleur en USB ; en Bluetooth, il devient une vibration. Les autres manettes vibrent simplement.|Mit einem DualSense beim Start des Streams: Haptik, adaptive Trigger und Lichtleiste des Spiels. Haptik ist über USB am besten; über Bluetooth wird sie zu Vibration. Andere Controller vibrieren einfach.|مع DualSense متصل عند بدء البث: الاستجابة اللمسية والزنادان المتكيّفان وشريط الضوء من اللعبة. اللمس أفضل عبر USB، وعبر Bluetooth يصبح اهتزازًا. الوحدات الأخرى تهتز اهتزازًا عاديًا.
Haptics, adaptive triggers and light bar from the game.|Retour haptique, gâchettes adaptatives et barre lumineuse du jeu.|Haptik, adaptive Trigger und Lichtleiste aus dem Spiel.|الاستجابة اللمسية والزنادان المتكيّفان وشريط الضوء من اللعبة.
Vibration|Vibration|Vibration|الاهتزاز
Weak|Faible|Schwach|ضعيف
How strong the controller shakes. Changing it lets you feel it now; a DualSense on Bluetooth stays still here, but not in a stream. If the PS5's own setting is weaker, that one counts.|La force des vibrations. En le changeant, vous la sentez tout de suite ; une DualSense en Bluetooth reste immobile ici, mais pas pendant un stream. Si le paramètre de la PS5 est plus faible, c'est lui qui compte.|Wie stark der Controller vibriert. Beim Ändern spürst du es sofort; ein DualSense über Bluetooth bleibt hier still, im Stream aber nicht. Ist die Einstellung der PS5 schwächer, gilt sie.|قوة اهتزاز وحدة التحكم. تشعر بها عند تغييرها؛ يبقى DualSense عبر Bluetooth ساكنًا هنا لكن ليس أثناء البث. إذا كان إعداد PS5 أضعف فهو المعتمد.
Trigger strength|Force des gâchettes|Trigger-Stärke|قوة الزنادين
How hard L2 and R2 push back, in games that use it. If the PS5's own setting is weaker, that one counts.|La résistance de L2 et R2, dans les jeux qui l'utilisent. Si le paramètre de la PS5 est plus faible, c'est lui qui compte.|Wie stark L2 und R2 dagegenhalten, in Spielen, die es nutzen. Ist die Einstellung der PS5 schwächer, gilt sie.|مقدار مقاومة L2 وR2 في الألعاب التي تستخدمها. إذا كان إعداد PS5 أضعف فهو المعتمد.
Light bar|Barre lumineuse|Lichtleiste|شريط الضوء
The DualSense's light while a game doesn't choose one itself.|La lumière de la DualSense quand le jeu n'en choisit pas.|Das Licht des DualSense, solange das Spiel keines wählt.|ضوء DualSense ما دامت اللعبة لا تختار لونًا.
PS5's|Celle de la PS5|Von der PS5|لون PS5
Volume|Volume|Lautstärke|مستوى الصوت
The stream's sound on this PC. Also in the Control Center, while you play.|Le son du stream sur ce PC. Aussi dans le Control Center, pendant le jeu.|Der Ton des Streams auf diesem PC. Auch im Control Center beim Spielen.|صوت البث على هذا الكمبيوتر. وأيضًا في Control Center أثناء اللعب.
Sound balance|Équilibre du son|Klangbalance|توازن الصوت
Voices|Voix|Stimmen|الأصوات البشرية
Night makes quiet sounds louder and loud ones softer. Voices lowers the bass and lifts speech.|Nuit rend les sons faibles plus forts et les forts plus doux. Voix baisse les basses et fait ressortir la parole.|Nacht macht Leises lauter und Lautes leiser. Stimmen senkt den Bass und hebt Sprache an.|«ليلي» يرفع الأصوات الهادئة ويخفض العالية. «الأصوات البشرية» يخفض الجهير ويبرز الكلام.
Microphone|Micro|Mikrofon|الميكروفون
Talk in party and game chat. The stream starts with the mic muted: press the DualSense's mic button, or Mic in the Control Center, to talk. A headset avoids the game's sound echoing back.|Parlez dans les discussions de groupe et de jeu. Le stream démarre micro coupé : appuyez sur le bouton micro de la DualSense, ou sur Mic dans le Control Center, pour parler. Un casque évite l'écho du jeu.|Sprich im Party- und Spielchat. Der Stream startet stumm: Drücke die Mikrofontaste am DualSense oder Mic im Control Center, um zu sprechen. Ein Headset vermeidet Echo vom Spiel.|تحدث في دردشة المجموعة واللعبة. يبدأ البث والميكروفون مكتوم: اضغط زر الميكروفون في DualSense أو Mic في Control Center للتحدث. سماعة الرأس تمنع صدى صوت اللعبة.
Start with the mic|Démarrer avec le micro|Beim Start ist das Mikrofon|بدء البث والميكروفون
Muted|Coupé|Stumm|مكتوم
Muted is how a PS5 starts. On: the mic is live as soon as the stream connects.|Coupé, comme au démarrage d'une PS5. Oui : le micro est actif dès que le stream se connecte.|Stumm, wie eine PS5 startet. Ein: Das Mikrofon ist an, sobald der Stream steht.|«مكتوم» كما تبدأ PS5. «تشغيل»: الميكروفون مفتوح فور اتصال البث.
Mic check|Test du micro|Mikrofontest|فحص الميكروفون
See if PSRelay hears you, before you start. Nothing is recorded or sent.|Voyez si PSRelay vous entend, avant de commencer. Rien n'est enregistré ni envoyé.|Sieh vor dem Start, ob PSRelay dich hört. Nichts wird aufgenommen oder gesendet.|تحقق من أن PSRelay يسمعك قبل البدء. لا يُسجَّل شيء ولا يُرسل.
Select|Choisir|Wählen|اختيار
Back|Retour|Zurück|رجوع
Close|Fermer|Schließen|إغلاق
Cancel|Annuler|Abbrechen|إلغاء
OK|OK|OK|موافق
Done|Terminé|Fertig|تم
Next|Suivant|Weiter|التالي
Later|Plus tard|Später|لاحقًا
Not now|Pas maintenant|Jetzt nicht|ليس الآن
Allow|Autoriser|Erlauben|سماح
Change|Changer|Ändern|تغيير
Remove|Supprimer|Entfernen|إزالة
Rename|Renommer|Umbenennen|إعادة تسمية
Restore|Rétablir|Zurücksetzen|استعادة
Browse|Parcourir|Durchsehen|تصفح
Page|Page|Seite|الصفحة
Top / Bottom|Haut / Bas|Oben / Unten|أعلى / أسفل
Move|Bouger|Bewegen|تحريك
Play|Jouer|Spielen|لعب
Play,|Jouer,|Spielen,|لعب،
Connect,|Connecter,|Verbinden,|اتصال،
Play again|Rejouer|Nochmal spielen|العب مجددًا
Try again|Réessayer|Nochmal versuchen|حاول مجددًا
Are you sure?|Êtes-vous sûr ?|Bist du sicher?|هل أنت متأكد؟
Hold to leave|Maintenir pour quitter|Zum Verlassen halten|اضغط مطولًا للخروج
Hold OK|Maintenir OK|OK halten|اضغط OK مطولًا
Other PS5|Autre PS5|Andere PS5|PS5 أخرى
Your PS5s|Vos PS5|Deine PS5s|أجهزة PS5 لديك
Your PS5|Votre PS5|Deine PS5|جهاز PS5
Which PS5 it is|De quelle PS5 il s'agit|Welche PS5 es ist|أي طراز PS5 هو
This is my PS5|C'est ma PS5|Das ist meine PS5|هذا هو جهازي
Use this PS5|Utiliser cette PS5|Diese PS5 nutzen|استخدام هذا الجهاز
PS5 options|Options de la PS5|PS5-Optionen|خيارات PS5
Rename or remove|Renommer ou supprimer|Umbenennen oder entfernen|إعادة التسمية أو الإزالة
Connect at home|Connecter à la maison|Zu Hause verbinden|اتصال في المنزل
Connect through PSN|Connecter via PSN|Über PSN verbinden|اتصال عبر PSN
Connect to {}|Se connecter à {}|Mit {} verbinden|الاتصال بـ {}
Connecting to {}|Connexion à {}|Verbinde mit {}|جارٍ الاتصال بـ {}
Connecting|Connexion|Verbinden|جارٍ الاتصال
Connecting through PSN|Connexion via PSN|Verbinden über PSN|جارٍ الاتصال عبر PSN
Connecting on start|Connexion au démarrage|Verbinden beim Start|الاتصال عند البدء
Connecting on start: {}|Connexion au démarrage : {}|Verbinden beim Start: {}|الاتصال عند البدء: {}
Connect now|Connecter maintenant|Jetzt verbinden|اتصل الآن
Waking {}|Réveil de {}|Wecke {}|جارٍ إيقاظ {}
Wake|Réveil|Wecken|إيقاظ
Streaming|Streaming|Streamen|البث
Ready in about 6 s|Prête en 6 s environ|Bereit in etwa 6 s|جاهز خلال نحو 6 ث
Ready to play|Prête à jouer|Spielbereit|جاهز للعب
Home|Accueil|Startseite|الرئيسية
Home network|Réseau local|Heimnetz|الشبكة المنزلية
Through PSN|Via PSN|Über PSN|عبر PSN
Via PSN|Via PSN|Über PSN|عبر PSN
Away, via PSN|Ailleurs, via PSN|Unterwegs, über PSN|خارج المنزل عبر PSN
Sign in to PSN|Se connecter à PSN|Bei PSN anmelden|تسجيل الدخول إلى PSN
16 ms last time|16 ms dernièrement|zuletzt 16 ms|16 مللي ثانية آخر مرة
Rest mode|Mode repos|Ruhemodus|وضع السكون
All streams|Tous les streams|Alle Streams|كل البثوث
No streams yet|Aucun stream|Noch keine Streams|لا بث بعد
No streams yet.|Aucun stream.|Noch keine Streams.|لا بث بعد.
Your first stream goes here|Votre premier stream ira ici|Hier steht dein erster Stream|سيظهر أول بث لك هنا
How long you played and how smooth it was|Combien de temps vous avez joué et si c'était fluide|Wie lange du gespielt hast und wie flüssig es war|كم لعبت وكم كان البث سلسًا
Last stream, 48 min with one reconnect|Dernier stream, 48 min avec une reconnexion|Letzter Stream, 48 Min. mit einmal Wiederverbinden|آخر بث، 48 د مع إعادة اتصال واحدة
Last stream, {}|Dernier stream, {}|Letzter Stream, {}|آخر بث، {}
Your week|Votre semaine|Deine Woche|أسبوعك
Battery|Batterie|Akku|البطارية
Battery 55%|Batterie 55 %|Akku 55 %|البطارية 55%
Controller battery|Batterie de la manette|Controller-Akku|بطارية وحدة التحكم
Half|À moitié|Halb|نصف
Low|Faible|Niedrig|منخفضة
Almost empty|Presque vide|Fast leer|شبه فارغة
Bluetooth, battery 55%|Bluetooth, batterie 55 %|Bluetooth, Akku 55 %|Bluetooth، البطارية 55%
Bluetooth, battery half|Bluetooth, batterie à moitié|Bluetooth, Akku halb|Bluetooth، نصف البطارية
Cable|Câble|Kabel|كابل
Wi-Fi strong|Wi-Fi fort|WLAN stark|Wi-Fi قوي
Wi-Fi fair|Wi-Fi moyen|WLAN mittel|Wi-Fi متوسط
Wi-Fi weak|Wi-Fi faible|WLAN schwach|Wi-Fi ضعيف
Wi-Fi very weak|Wi-Fi très faible|WLAN sehr schwach|Wi-Fi ضعيف جدًا
Settings, update ready|Paramètres, mise à jour prête|Einstellungen, Update bereit|الإعدادات، تحديث جاهز
Controller|Manette|Controller|وحدة التحكم
Controller disconnected|Manette déconnectée|Controller getrennt|انقطعت وحدة التحكم
{} connected|{} connectée|{} verbunden|تم توصيل {}
{} disconnected|{} déconnectée|{} getrennt|انقطع {}
Use the TV remote, or connect a controller.|Utilisez la télécommande ou connectez une manette.|Nimm die Fernbedienung oder verbinde einen Controller.|استخدم جهاز التحكم عن بعد أو وصّل وحدة تحكم.
Use the mouse or keyboard, or connect a controller.|Utilisez la souris ou le clavier, ou connectez une manette.|Nimm Maus oder Tastatur oder verbinde einen Controller.|استخدم الفأرة أو لوحة المفاتيح أو وصّل وحدة تحكم.
Xbox controller|Manette Xbox|Xbox-Controller|وحدة تحكم Xbox
Switch controller|Manette Switch|Switch-Controller|وحدة تحكم Switch
Xbox Wireless Controller|Manette sans fil Xbox|Xbox Wireless Controller|وحدة تحكم Xbox اللاسلكية
DualSense Wireless Controller|Manette sans fil DualSense|DualSense Wireless-Controller|وحدة تحكم DualSense اللاسلكية
Wireless Controller|Manette sans fil|Wireless-Controller|وحدة تحكم لاسلكية
Add a PS5|Ajouter une PS5|PS5 hinzufügen|إضافة PS5
Add from your PlayStation account|Ajouter depuis votre compte PlayStation|Über dein PlayStation-Konto hinzufügen|إضافة من حساب PlayStation
Finds your PS5s and works away from home too|Trouve vos PS5 et marche aussi hors de chez vous|Findet deine PS5s und geht auch unterwegs|يجد أجهزة PS5 لديك ويعمل خارج المنزل أيضًا
Look for PS5s on this network|Chercher les PS5 sur ce réseau|PS5s in diesem Netz suchen|البحث عن PS5 على هذه الشبكة
Look for your PS5 on this network?|Chercher votre PS5 sur ce réseau ?|Deine PS5 in diesem Netz suchen?|هل تريد البحث عن PS5 على هذه الشبكة؟
Look on this network|Chercher sur ce réseau|In diesem Netz suchen|البحث على هذه الشبكة
Finds PS5s on your home network, like Sony's app.|Trouve les PS5 de votre réseau, comme l'application de Sony.|Findet PS5s im Heimnetz, wie Sonys App.|يجد PS5 على شبكتك المنزلية مثل تطبيق Sony.
PSRelay sends a short discovery message to the devices on your home network to find PS5s, the way Sony's Remote Play app does. Nothing leaves your network. Off: only PS5s you add, and PSN.|PSRelay envoie un court message aux appareils de votre réseau pour trouver les PS5, comme l'application de Sony. Rien ne quitte votre réseau. Non : seulement les PS5 que vous ajoutez, et PSN.|PSRelay sendet eine kurze Suchnachricht an die Geräte im Heimnetz, um PS5s zu finden, wie Sonys App. Nichts verlässt dein Netz. Aus: nur PS5s, die du hinzufügst, und PSN.|يرسل PSRelay رسالة بحث قصيرة إلى أجهزة شبكتك المنزلية لإيجاد PS5، كما يفعل تطبيق Sony. لا شيء يغادر شبكتك. الإيقاف: أجهزة PS5 التي تضيفها وPSN فقط.
To find PS5s at home, PSRelay sends a short discovery message to the devices on your local network, the way Sony's Remote Play app does. Nothing leaves your network, and nothing is read from the other devices.|Pour trouver les PS5 chez vous, PSRelay envoie un court message aux appareils de votre réseau local, comme l'application de Sony. Rien ne quitte votre réseau et rien n'est lu sur les autres appareils.|Um PS5s zu Hause zu finden, sendet PSRelay eine kurze Suchnachricht an die Geräte in deinem Netz, wie Sonys App. Nichts verlässt dein Netz, und von anderen Geräten wird nichts gelesen.|لإيجاد أجهزة PS5 في المنزل يرسل PSRelay رسالة بحث قصيرة إلى أجهزة شبكتك، كما يفعل تطبيق Sony. لا شيء يغادر شبكتك ولا يُقرأ شيء من الأجهزة الأخرى.
You can change this any time under Your PS5s. Without it, PSRelay connects to the PS5s you add and through PSN.|Vous pouvez changer cela à tout moment dans Vos PS5. Sans cela, PSRelay se connecte aux PS5 que vous ajoutez et via PSN.|Du kannst das jederzeit unter Deine PS5s ändern. Ohne das verbindet PSRelay mit PS5s, die du hinzufügst, und über PSN.|يمكنك تغيير ذلك في أي وقت من «أجهزة PS5 لديك». بدونه يتصل PSRelay بأجهزة PS5 التي تضيفها وعبر PSN.
Tries your home network first, then PSN|Essaie d'abord votre réseau, puis PSN|Erst Heimnetz, dann PSN|يجرب شبكتك أولًا ثم PSN
Only on your home network, never through PSN|Seulement sur votre réseau, jamais via PSN|Nur im Heimnetz, nie über PSN|على شبكتك فقط، لا عبر PSN أبدًا
Always through PSN. Connects sooner when you're away|Toujours via PSN. Plus rapide quand vous êtes ailleurs|Immer über PSN. Schneller, wenn du unterwegs bist|دائمًا عبر PSN. أسرع عندما تكون خارج المنزل
PlayStation account|Compte PlayStation|PlayStation-Konto|حساب PlayStation
Signed in to PlayStation|Connecté à PlayStation|Bei PlayStation angemeldet|تم الدخول إلى PlayStation
Sign in|Se connecter|Anmelden|تسجيل الدخول
Pairing helper (chiaki-ng)|Outil d'association (chiaki-ng)|Kopplungshilfe (chiaki-ng)|أداة الإقران (chiaki-ng)
Used only to pair PS5s on your network. Built in, nothing to install.|Sert seulement à associer les PS5 de votre réseau. Intégré, rien à installer.|Nur zum Koppeln von PS5s im Heimnetz. Eingebaut, nichts zu installieren.|لإقران أجهزة PS5 على شبكتك فقط. مدمجة ولا تحتاج إلى تثبيت.
Play your PS5 here|Jouez à votre PS5 ici|Spiele deine PS5 hier|العب على PS5 من هنا
Add it once. After that it's one press.|Ajoutez-la une fois. Ensuite, un seul appui.|Einmal hinzufügen. Danach reicht ein Druck.|أضفه مرة واحدة، وبعدها ضغطة واحدة تكفي.
Sign in with PlayStation|Se connecter avec PlayStation|Mit PlayStation anmelden|الدخول عبر PlayStation
This PC|Ce PC|Dieser PC|هذا الكمبيوتر
This TV|Cette TV|Dieser Fernseher|هذا التلفزيون
this PC|ce PC|diesem PC|هذا الكمبيوتر
this TV|cette TV|diesem Fernseher|هذا التلفزيون
PS5 found|PS5 trouvée|PS5 gefunden|تم العثور على PS5
A controller|Une manette|Ein Controller|وحدة تحكم
Router|Routeur|Router|جهاز التوجيه
Up for your PS5s|Haut pour vos PS5|Hoch für deine PS5s|أعلى لأجهزة PS5
During the stream, hold|Pendant le stream, maintenez|Halte im Stream|أثناء البث اضغط مطولًا
During the stream, press|Pendant le stream, appuyez sur|Drücke im Stream|أثناء البث اضغط
for the Control Center.|pour le Control Center.|für das Control Center.|لفتح Control Center.
for the stream menu.|pour le menu du stream.|für das Stream-Menü.|لفتح قائمة البث.
or press|ou appuyez sur|oder drücke|أو اضغط
On home, press Up for|À l'accueil, appuyez sur Haut pour|Drücke auf der Startseite Hoch für|في الرئيسية اضغط أعلى من أجل
Hold|Maintenez|Halte|اضغط مطولًا
on a PS5 in the list to rename or remove it.|sur une PS5 de la liste pour la renommer ou la supprimer.|auf einer PS5 in der Liste, um sie umzubenennen oder zu entfernen.|على جهاز PS5 في القائمة لإعادة تسميته أو إزالته.
On home,|À l'accueil,|Auf der Startseite:|في الرئيسية،
then|puis|dann|ثم
opens Settings.|ouvre les paramètres.|öffnet die Einstellungen.|يفتح الإعدادات.
In Settings,|Dans les paramètres,|In den Einstellungen:|في الإعدادات،
and|et|und|و
jump to the top and bottom.|vont tout en haut et tout en bas.|springen nach oben und unten.|ينقلان إلى الأعلى والأسفل.
switch between your PS5s.|passent d'une PS5 à l'autre.|wechseln zwischen deinen PS5s.|يبدّلان بين أجهزة PS5.
After a stream,|Après un stream,|Nach einem Stream:|بعد البث،
shows every number.|montre tous les chiffres.|zeigt alle Werte.|يعرض كل الأرقام.
Tip|Astuce|Tipp|نصيحة
A cable is steadier than Wi-Fi, on the PS5 and here.|Un câble est plus stable que le Wi-Fi, sur la PS5 et ici.|Ein Kabel ist stabiler als WLAN, an der PS5 und hier.|الكابل أثبت من Wi-Fi، على PS5 وهنا.
Settings, Picture has a test that suggests settings for {}.|Paramètres, Image propose un test qui suggère des paramètres pour {}.|Unter Einstellungen, Bild gibt es einen Test, der Einstellungen für {} vorschlägt.|في الإعدادات، الصورة اختبار يقترح إعدادات مناسبة لـ {}.
second so far, usually about 6 s|seconde, d'habitude environ 6 s|Sekunde bisher, meist etwa 6 s|ثانية حتى الآن، والمعتاد نحو 6 ث
seconds so far, usually about 6 s|secondes, d'habitude environ 6 s|Sekunden bisher, meist etwa 6 s|ثانية حتى الآن، والمعتاد نحو 6 ث
second so far|seconde|Sekunde bisher|ثانية حتى الآن
seconds so far|secondes|Sekunden bisher|ثانية حتى الآن
seconds|secondes|Sekunden|ثوانٍ
second|seconde|Sekunde|ثانية
stopped after 6 s|arrêté après 6 s|nach 6 s gestoppt|توقف بعد 6 ث
cancelled while connecting|annulé pendant la connexion|beim Verbinden abgebrochen|أُلغي أثناء الاتصال
Connected in|Connecté en|Verbunden in|اتصل خلال
try 1 of 3|essai 1 sur 3|Versuch 1 von 3|المحاولة 1 من 3
Next try|Prochain essai|Nächster Versuch|المحاولة التالية
Couldn't connect|Connexion impossible|Verbindung nicht möglich|تعذر الاتصال
Couldn't reach {}|Impossible de joindre {}|{} ist nicht erreichbar|تعذر الوصول إلى {}
Something went wrong while connecting. Try again.|Un problème est survenu pendant la connexion. Réessayez.|Beim Verbinden ging etwas schief. Versuche es nochmal.|حدث خطأ أثناء الاتصال. حاول مجددًا.
The PS5 did not answer|La PS5 n'a pas répondu|Die PS5 hat nicht geantwortet|لم تستجب PS5
Open settings|Ouvrir les paramètres|Einstellungen öffnen|فتح الإعدادات
Rest mode help|Aide du mode repos|Hilfe zum Ruhemodus|مساعدة وضع السكون
Link now|Associer|Jetzt koppeln|إقران الآن
Let PSRelay wake your PS5|Laissez PSRelay réveiller votre PS5|Lass PSRelay deine PS5 wecken|دع PSRelay يوقظ PS5
Now:|Maintenant :|Jetzt:|الآن:
For next time:|Pour la prochaine fois :|Fürs nächste Mal:|للمرة القادمة:
on the PS5, open Settings, System, Power Saving, then Features Available in Rest Mode. Turn on|sur la PS5, ouvrez Paramètres, Système, Gestion de l'alimentation, puis Fonctionnalités disponibles en mode repos. Activez|öffne an der PS5 Einstellungen, System, Energie sparen, dann Im Ruhemodus verfügbare Funktionen. Schalte ein:|على PS5 افتح الإعدادات، النظام، حفظ الطاقة، ثم الميزات المتوفرة في وضع السكون. شغّل
Stay Connected to the Internet|Rester connecté à Internet|Mit dem Internet verbunden bleiben|ابق على اتصال دائم بالإنترنت
Enable Turning On PS5 from Network|Autoriser la mise sous tension de la PS5 depuis le réseau|Einschalten der PS5 aus dem Netzwerk aktivieren|تمكين تشغيل جهاز PS5 من الشبكة
Reconnecting|Reconnexion|Wiederverbinden|إعادة الاتصال
Reconnecting through PSN|Reconnexion via PSN|Wiederverbinden über PSN|إعادة الاتصال عبر PSN
Reconnect|Reconnecter|Wiederverbinden|إعادة الاتصال
Kept connection|Connexion gardée|Verbindung gehalten|اتصال محفوظ
{}. Your game is still running on the PS5.|{}. Votre jeu tourne toujours sur la PS5.|{}. Dein Spiel läuft auf der PS5 weiter.|{}. ما زالت لعبتك تعمل على PS5.
The connection dropped for a moment|La connexion a coupé un instant|Die Verbindung war kurz weg|انقطع الاتصال لحظة
The network went quiet for 8 s|Le réseau s'est tu pendant 8 s|Das Netz war 8 s still|سكتت الشبكة 8 ث
Still reconnecting. Choose End stream to stop.|Reconnexion en cours. Choisissez Terminer le stream pour arrêter.|Verbinde noch. Wähle Stream beenden, um aufzuhören.|ما زال يعيد الاتصال. اختر «إنهاء البث» للتوقف.
End stream|Terminer le stream|Stream beenden|إنهاء البث
Resume|Reprendre|Fortsetzen|متابعة
Mark this|Marquer|Markieren|تعليم اللحظة
Sleep timer|Minuterie|Sleeptimer|مؤقت النوم
Sound|Son|Ton|الصوت
Wi-Fi mode|Mode Wi-Fi|WLAN-Modus|وضع Wi-Fi
Video|Vidéo|Video|الفيديو
Your streams|Vos streams|Deine Streams|البثوث لديك
9 streams, 7 h 11 min in 30 days|9 streams, 7 h 11 min en 30 jours|9 Streams, 7 Std. 11 Min. in 30 Tagen|9 بثوث، 7 س 11 د في 30 يومًا
9 streams, 11 min in 30 days|9 streams, 11 min en 30 jours|9 Streams, 11 Min. in 30 Tagen|9 بثوث، 11 د في 30 يومًا
48 min|48 min|48 Min.|48 د
1 h 35 min|1 h 35 min|1 Std. 35 Min.|1 س 35 د
1 h|1 h|1 Std.|1 س
a minute|une minute|eine Minute|دقيقة
less than a minute|moins d'une minute|unter einer Minute|أقل من دقيقة
, 1 h 35 min|, 1 h 35 min|, 1 Std. 35 Min.|، 1 س 35 د
, 48 minutes|, 48 minutes|, 48 Minuten|، 48 دقيقة
, 48 min|, 48 min|, 48 Min.|، 48 د
5 h 10 min in the last two weeks|5 h 10 min ces deux dernières semaines|5 Std. 10 Min. in den letzten zwei Wochen|5 س 10 د في آخر أسبوعين
48 min in 1 stream|48 min en 1 stream|48 Min. in 1 Stream|48 د في بث 1
48 min in 3 streams|48 min en 3 streams|48 Min. in 3 Streams|48 د في 3 بثوث
1 h 20 min in 3 streams|1 h 20 min en 3 streams|1 Std. 20 Min. in 3 Streams|1 س 20 د في 3 بثوث
1 h 20 min in 1 stream|1 h 20 min en 1 stream|1 Std. 20 Min. in 1 Stream|1 س 20 د في بث 1
Today|Aujourd'hui|Heute|اليوم
Today, {}|Aujourd'hui, {}|Heute, {}|اليوم، {}
Excellent|Excellent|Sehr gut|ممتاز
Good|Bon|Gut|جيد
Fair|Moyen|Mittel|متوسط
Poor|Mauvais|Schlecht|سيئ
Great|Très bon|Sehr gut|رائع
All|Tous|Alle|الكل
PSN|PSN|PSN|PSN
Month|Mois|Monat|الشهر
Totals|Totaux|Gesamt|المجموع
Compare|Comparer|Vergleichen|مقارنة
Stop comparing|Ne plus comparer|Vergleich beenden|إيقاف المقارنة
Every number|Tous les chiffres|Alle Werte|كل الأرقام
Fewer numbers|Moins de chiffres|Weniger Werte|أرقام أقل
This day's streams|Streams de ce jour|Streams dieses Tages|بثوث هذا اليوم
Other month|Autre mois|Anderer Monat|شهر آخر
All days|Tous les jours|Alle Tage|كل الأيام
Each chip is 15 minutes.|Chaque jeton vaut 15 minutes.|Jeder Chip steht für 15 Minuten.|كل قطعة تمثل 15 دقيقة.
Each chip is 1 hour.|Chaque jeton vaut 1 heure.|Jeder Chip steht für 1 Stunde.|كل قطعة تمثل 1 ساعة.
Each chip is 2 hours.|Chaque jeton vaut 2 heures.|Jeder Chip steht für 2 Stunden.|كل قطعة تمثل 2 ساعة.
No streams this day.|Aucun stream ce jour-là.|Keine Streams an diesem Tag.|لا بث في هذا اليوم.
No streams that day.|Aucun stream ce jour-là.|Keine Streams an diesem Tag.|لا بث في ذلك اليوم.
Pick another stream to put over this one.|Choisissez un autre stream à comparer à celui-ci.|Wähle einen anderen Stream zum Vergleichen.|اختر بثًا آخر لمقارنته بهذا.
over {}, dashed|comparé au {}, en pointillés|gegen {}, gestrichelt|مقابل {}، بخط متقطع
{} for {}, against {} for {}. Bitrate, minute by minute:|{} pendant {}, contre {} pendant {}. Débit, minute par minute :|{} über {}, gegen {} über {}. Bitrate, Minute für Minute:|{} لمدة {}، مقابل {} لمدة {}. معدل البت دقيقة بدقيقة:
{} stream, {}, {}, {}|Stream {}, {}, {}, {}|{}, Stream vom {}, {}, {}|بث {}، {}، {}، {}
Bitrate, minute by minute|Débit, minute par minute|Bitrate, Minute für Minute|معدل البت دقيقة بدقيقة
One of these has no minute by minute record.|L'un des deux n'a pas de relevé minute par minute.|Für einen davon gibt es keine Werte je Minute.|أحدهما ليس له سجل لكل دقيقة.
No minute by minute record for this stream.|Pas de relevé minute par minute pour ce stream.|Für diesen Stream gibt es keine Werte je Minute.|لا يوجد سجل لكل دقيقة لهذا البث.
Better|Mieux|Besser|أفضل
Worse|Moins bien|Schlechter|أسوأ
was 62|était 62|war 62|كان 62
Better than the time before|Mieux que la fois d'avant|Besser als beim letzten Mal|أفضل من المرة السابقة
Worse than the time before|Moins bien que la fois d'avant|Schlechter als beim letzten Mal|أسوأ من المرة السابقة
About the same as before|À peu près comme avant|Etwa wie vorher|تقريبًا كما كان
Delay|Délai|Verzögerung|التأخير
ms delay|ms de délai|ms Verzögerung|مللي ثانية تأخير
Frames lost|Images perdues|Verlorene Bilder|الإطارات المفقودة
Reconnects|Reconnexions|Neu verbunden|مرات إعادة الاتصال
Freezes|Blocages|Aussetzer|التجمدات
Packet loss|Paquets perdus|Paketverlust|فقد الحزم
PC delay|Délai du PC|PC-Verzögerung|تأخير الكمبيوتر
TV delay|Délai de la TV|TV-Verzögerung|تأخير التلفزيون
PS5 aimed for|Visé par la PS5|Ziel der PS5|هدف PS5
Lowest frame rate|Fréquence la plus basse|Niedrigste Bildrate|أدنى معدل إطارات
59 frames a second|59 images par seconde|59 Bilder pro Sekunde|59 إطارًا في الثانية
Not measured|Non mesuré|Nicht gemessen|لم يُقس
Minute|Minute|Minute|الدقيقة
Minute 22|Minute 22|Minute 22|الدقيقة 22
Minute 22 to 25|Minutes 22 à 25|Minute 22 bis 25|الدقيقة 22 إلى 25
Best minute|Meilleure minute|Beste Minute|أفضل دقيقة
Worst minute|Pire minute|Schlechteste Minute|أسوأ دقيقة
Best:|Meilleur :|Beste:|الأفضل:
Worst:|Pire :|Schlechteste:|الأسوأ:
You marked minute 12.|Vous avez marqué la minute 12.|Du hast Minute 12 markiert.|علّمت الدقيقة 12.
No rough patches.|Aucun passage difficile.|Keine schwachen Stellen.|لا فترات سيئة.
No rough patches. You marked minute 12.|Aucun passage difficile. Vous avez marqué la minute 12.|Keine schwachen Stellen. Du hast Minute 12 markiert.|لا فترات سيئة. علّمت الدقيقة 12.
One rough patch, from minute 22 to 25.|Un passage difficile, de la minute 22 à 25.|Eine schwache Stelle, Minute 22 bis 25.|فترة سيئة واحدة، من الدقيقة 22 إلى 25.
One rough patch, at minute 22.|Un passage difficile, à la minute 22.|Eine schwache Stelle, bei Minute 22.|فترة سيئة واحدة عند الدقيقة 22.
One rough patch, from minute 22 to 25. {}|Un passage difficile, de la minute 22 à 25. {}|Eine schwache Stelle, Minute 22 bis 25. {}|فترة سيئة واحدة، من الدقيقة 22 إلى 25. {}
One rough patch, at minute 22. {}|Un passage difficile, à la minute 22. {}|Eine schwache Stelle, bei Minute 22. {}|فترة سيئة واحدة عند الدقيقة 22. {}
{} rough patches, the longest from minute 22 to 25.|{} passages difficiles, le plus long de la minute 22 à 25.|{} schwache Stellen, die längste Minute 22 bis 25.|{} فترات سيئة، أطولها من الدقيقة 22 إلى 25.
The connection {} dropped and PSRelay was back in 9 s.|La connexion {} a coupé et PSRelay est revenu en 9 s.|Die Verbindung {} brach ab, PSRelay war nach 9 s zurück.|انقطع الاتصال {} وعاد PSRelay خلال 9 ث.
The connection {} dropped and PSRelay was back.|La connexion {} a coupé et PSRelay est revenu.|Die Verbindung {} brach ab, PSRelay kam zurück.|انقطع الاتصال {} وعاد PSRelay.
The connection {} dropped 2 times and PSRelay reconnected each time.|La connexion {} a coupé 2 fois et PSRelay s'est reconnecté à chaque fois.|Die Verbindung {} brach 2-mal ab, PSRelay hat sich jedes Mal neu verbunden.|انقطع الاتصال {} 2 مرات وأعاد PSRelay الاتصال كل مرة.
{} You marked minute 12.|{} Vous avez marqué la minute 12.|{} Du hast Minute 12 markiert.|{} علّمت الدقيقة 12.
through PSN|via PSN|über PSN|عبر PSN
on your home network|sur votre réseau|im Heimnetz|على شبكتك المنزلية
on the home network|sur le réseau local|im Heimnetz|على الشبكة المنزلية
one reconnect|une reconnexion|einmal neu verbunden|إعادة اتصال واحدة
{}, most likely|{}, très probablement|{}, höchstwahrscheinlich|{} على الأرجح
Your Wi-Fi|Votre Wi-Fi|Dein WLAN|شبكة Wi-Fi لديك
The internet|Internet|Das Internet|الإنترنت
PS5's Wi-Fi|Wi-Fi de la PS5|WLAN der PS5|Wi-Fi الخاص بـ PS5
Packets went missing between here and your PS5's home. Try a lower bitrate, or play at a quieter hour.|Des paquets se sont perdus entre ici et la maison de votre PS5. Essayez un débit plus bas, ou jouez à une heure plus calme.|Pakete gingen zwischen hier und dem Zuhause deiner PS5 verloren. Versuche eine niedrigere Bitrate oder spiele zu einer ruhigeren Zeit.|ضاعت حزم بين هنا ومنزل PS5. جرّب معدل بت أقل أو العب في وقت أهدأ.
Your records|Vos records|Deine Rekorde|أرقامك القياسية
Longest stream|Stream le plus long|Längster Stream|أطول بث
Your longest smooth stream yet|Votre plus long stream fluide|Dein längster flüssiger Stream|أطول بث سلس لك حتى الآن
In a row without a drop|D'affilée sans coupure|Hintereinander ohne Abbruch|على التوالي دون انقطاع
Good or better in 5 of 9|Bon ou mieux dans 5 sur 9|Gut oder besser in 5 von 9|جيد أو أفضل في 5 من 9
2.1 drops an hour|2.1 coupures par heure|2.1 Abbrüche pro Stunde|2.1 انقطاع في الساعة
Stream summary|Résumé du stream|Stream-Übersicht|ملخص البث
You ended the stream|Vous avez terminé le stream|Du hast den Stream beendet|أنهيت البث
The stream ended|Le stream est terminé|Der Stream ist zu Ende|انتهى البث
Some|Quelques-uns|Einige|بعض
Many|Beaucoup|Viele|كثير
None|Aucun|Keine|لا شيء
A little low|Un peu bas|Etwas niedrig|منخفض قليلًا
Slow|Lent|Langsam|بطيء
Slower|Plus lent|Langsamer|أبطأ
{} isn't in your list any more. Pick a PS5 and play from there.|{} n'est plus dans votre liste. Choisissez une PS5 et jouez depuis là.|{} ist nicht mehr in deiner Liste. Wähle eine PS5 und spiele von dort.|{} لم يعد في قائمتك. اختر PS5 والعب من هناك.
What's wrong?|Quel est le problème ?|Was stimmt nicht?|ما المشكلة؟
Blurry|Flou|Unscharf|ضبابية
It stutters|Ça saccade|Es ruckelt|تقطّع
Feels late|Réagit en retard|Reagiert spät|استجابة متأخرة
Won't connect|Pas de connexion|Verbindet nicht|لا يتصل
What your PS5 needs|Ce qu'il faut à votre PS5|Was deine PS5 braucht|ما تحتاجه PS5
Its own settings, each menu drawn|Ses propres paramètres, chaque menu dessiné|Ihre Einstellungen, jedes Menü gezeichnet|إعداداته الخاصة مع رسم كل قائمة
Its own settings, each menu drawn.|Ses propres paramètres, chaque menu dessiné.|Ihre Einstellungen, jedes Menü gezeichnet.|إعداداته الخاصة مع رسم كل قائمة.
Ready for away from home?|Prêt à jouer ailleurs ?|Bereit für unterwegs?|جاهز للعب خارج المنزل؟
Check it while you're still at home|Vérifiez tant que vous êtes chez vous|Prüfe es, solange du zu Hause bist|تحقق وأنت ما زلت في المنزل
Wi-Fi where you sit|Le Wi-Fi à votre place|WLAN an deinem Platz|Wi-Fi في مكان جلوسك
Live signal, and the quality it can carry|Le signal en direct et la qualité qu'il permet|Signal live und die Qualität, die es trägt|الإشارة مباشرة والجودة التي تتحملها
Messages|Messages|Meldungen|الرسائل
Notices from the last seven days|Les avis des sept derniers jours|Hinweise der letzten sieben Tage|إشعارات آخر سبعة أيام
Nothing in the last seven days.|Rien ces sept derniers jours.|Nichts in den letzten sieben Tagen.|لا شيء في آخر سبعة أيام.
Try these one at a time, from the top.|Essayez-les une par une, en partant du haut.|Probiere sie einzeln, von oben nach unten.|جرّبها واحدة واحدة من الأعلى.
A higher one sends more detail. It needs a steady connection.|Plus haute, elle envoie plus de détails. Il faut une connexion stable.|Eine höhere sendet mehr Details. Sie braucht eine stabile Verbindung.|الجودة الأعلى ترسل تفاصيل أكثر وتحتاج إلى اتصال ثابت.
30 gives each frame twice the data: clearer in motion, less smooth.|30 donne deux fois plus de données à chaque image : plus clair en mouvement, moins fluide.|30 gibt jedem Bild doppelt so viele Daten: klarer in Bewegung, weniger flüssig.|30 يعطي كل إطار ضعف البيانات: أوضح أثناء الحركة وأقل سلاسة.
How strong it is there, and which quality it can carry.|Sa force à cet endroit et la qualité qu'il permet.|Wie stark es dort ist und welche Qualität es trägt.|مدى قوته هناك والجودة التي يتحملها.
Hides glitches by keeping the last good picture.|Masque les défauts en gardant la dernière bonne image.|Verdeckt Fehler, indem das letzte gute Bild bleibt.|يخفي العيوب بإبقاء آخر صورة سليمة.
Hides glitches by keeping the last good picture|Masque les défauts en gardant la dernière bonne image|Verdeckt Fehler, indem das letzte gute Bild bleibt|يخفي العيوب بإبقاء آخر صورة سليمة
Most games and Slower games even out an uneven network. Shooters doesn't.|La plupart des jeux et Jeux plus lents lissent un réseau irrégulier. Tirs ne le fait pas.|„Die meisten Spiele“ und „Ruhigere Spiele“ gleichen ein ungleichmäßiges Netz aus. „Shooter“ nicht.|«معظم الألعاب» و«الألعاب الأبطأ» يسوّيان الشبكة غير المستقرة، بعكس «ألعاب التصويب».
On finds the most your connection holds.|Oui trouve le maximum que tient votre connexion.|Ein findet das Höchste, was deine Verbindung hält.|التشغيل يجد أقصى ما يتحمله اتصالك.
A lower one is easier on a weak connection.|Plus basse, elle ménage une connexion faible.|Eine niedrigere schont eine schwache Verbindung.|الجودة الأقل أخف على الاتصال الضعيف.
The TV's game mode|Le mode jeu de la TV|Der Spielmodus des Fernsehers|وضع الألعاب في التلفزيون
Turn it on in your TV's own picture settings. It is often the biggest gain.|Activez-le dans les paramètres d'image de la TV. C'est souvent le plus gros gain.|Schalte ihn in den Bildeinstellungen des Fernsehers ein. Das bringt oft am meisten.|شغّله من إعدادات صورة التلفزيون. غالبًا هو أكبر تحسين.
Shooters shows each frame the moment it's ready.|Tirs montre chaque image dès qu'elle est prête.|„Shooter“ zeigt jedes Bild, sobald es fertig ist.|«ألعاب التصويب» يعرض كل إطار لحظة جهوزه.
60 answers sooner than 30.|60 répond plus vite que 30.|60 reagiert schneller als 30.|60 أسرع استجابة من 30.
A cable instead of Wi-Fi|Un câble au lieu du Wi-Fi|Ein Kabel statt WLAN|كابل بدل Wi-Fi
From the PS5 to the router first. Through PSN, distance adds delay that no setting removes.|D'abord entre la PS5 et le routeur. Via PSN, la distance ajoute un délai qu'aucun paramètre n'enlève.|Zuerst von der PS5 zum Router. Über PSN bringt die Entfernung Verzögerung, die keine Einstellung nimmt.|من PS5 إلى جهاز التوجيه أولًا. عبر PSN تضيف المسافة تأخيرًا لا يزيله أي إعداد.
A VPN in the way|Un VPN sur le chemin|Ein VPN im Weg|VPN يعترض الطريق
Turn it off on this PC and try again.|Désactivez-le sur ce PC et réessayez.|Schalte es auf diesem PC aus und versuche es nochmal.|أوقفه على هذا الكمبيوتر وحاول مجددًا.
Turn it off on this TV and try again.|Désactivez-le sur cette TV et réessayez.|Schalte es auf diesem Fernseher aus und versuche es nochmal.|أوقفه على هذا التلفزيون وحاول مجددًا.
Away from home|Hors de chez vous|Unterwegs|خارج المنزل
Whether everything is ready for playing through PSN.|Si tout est prêt pour jouer via PSN.|Ob alles bereit ist, um über PSN zu spielen.|هل كل شيء جاهز للعب عبر PSN.
Set these once on the PS5 itself.|À régler une fois sur la PS5 elle-même.|Einmal an der PS5 selbst einstellen.|اضبطها مرة واحدة على PS5 نفسه.
Remote Play is on|La lecture à distance est activée|Remote Play ist an|اللعب عن بُعد مفعّل
It can wake up|Elle peut se réveiller|Sie kann aufwachen|يمكنه الاستيقاظ
Its software is up to date|Son logiciel est à jour|Ihre Software ist aktuell|برنامجه محدّث
The code to add it|Le code pour l'ajouter|Der Code zum Hinzufügen|رمز إضافته
Without it the PS5 answers nobody.|Sans cela, la PS5 ne répond à personne.|Ohne das antwortet die PS5 niemandem.|بدونه لا تستجيب PS5 لأحد.
Turn on Stay Connected to the Internet and Enable Turning On PS5 from Network. Then PSRelay can wake it, at home and away.|Activez Rester connecté à Internet et Autoriser la mise sous tension de la PS5 depuis le réseau. PSRelay peut alors la réveiller, chez vous et ailleurs.|Schalte Mit dem Internet verbunden bleiben und Einschalten der PS5 aus dem Netzwerk aktivieren ein. Dann kann PSRelay sie wecken, zu Hause und unterwegs.|شغّل «ابق على اتصال دائم بالإنترنت» و«تمكين تشغيل جهاز PS5 من الشبكة». عندها يستطيع PSRelay إيقاظه في المنزل وخارجه.
An old PS5 version can refuse Remote Play.|Une ancienne version de la PS5 peut refuser la lecture à distance.|Eine alte PS5-Version kann Remote Play verweigern.|قد يرفض إصدار قديم من PS5 اللعب عن بُعد.
Only needed once, and not at all when you add the PS5 from your PlayStation account.|Nécessaire une seule fois, et pas du tout si vous ajoutez la PS5 depuis votre compte PlayStation.|Nur einmal nötig, und gar nicht, wenn du die PS5 über dein PlayStation-Konto hinzufügst.|يلزم مرة واحدة فقط، ولا يلزم إذا أضفت PS5 من حساب PlayStation.
System|Système|System|النظام
Remote Play|Lecture à distance|Remote Play|اللعب عن بُعد
Enable Remote Play|Activer Lecture à distance|Remote Play aktivieren|تمكين اللعب عن بُعد
Power Saving|Gestion de l'alimentation|Energie sparen|حفظ الطاقة
Features Available in Rest Mode|Fonctionnalités disponibles en mode repos|Im Ruhemodus verfügbare Funktionen|الميزات المتوفرة في وضع السكون
System Software|Logiciel système|Systemsoftware|برنامج النظام
System Software Update and Settings|Mise à jour et paramètres du logiciel système|Systemsoftware-Update und -Einstellungen|تحديث برنامج النظام وإعداداته
Link Device|Associer le périphérique|Gerät koppeln|إقران الجهاز
Settings, System, Power Saving, Features Available in Rest Mode|Paramètres, Système, Gestion de l'alimentation, Fonctionnalités disponibles en mode repos|Einstellungen, System, Energie sparen, Im Ruhemodus verfügbare Funktionen|الإعدادات، النظام، حفظ الطاقة، الميزات المتوفرة في وضع السكون
Settings, System, Remote Play, Enable Remote Play|Paramètres, Système, Lecture à distance, Activer Lecture à distance|Einstellungen, System, Remote Play, Remote Play aktivieren|الإعدادات، النظام، اللعب عن بُعد، تمكين اللعب عن بُعد
Settings, System, Remote Play, Link Device|Paramètres, Système, Lecture à distance, Associer le périphérique|Einstellungen, System, Remote Play, Gerät koppeln|الإعدادات، النظام، اللعب عن بُعد، إقران الجهاز
Settings, System, System Software, System Software Update and Settings|Paramètres, Système, Logiciel système, Mise à jour et paramètres du logiciel système|Einstellungen, System, Systemsoftware, Systemsoftware-Update und -Einstellungen|الإعدادات، النظام، برنامج النظام، تحديث برنامج النظام وإعداداته
Do these at home, where you can still walk over to the PS5.|Faites-le chez vous, tant que la PS5 est à portée de main.|Mach das zu Hause, wo du noch zur PS5 gehen kannst.|افعل ذلك في المنزل حيث يمكنك الوصول إلى PS5.
Rest mode answers|Le mode repos répond|Ruhemodus antwortet|وضع السكون يستجيب
Tested through PSN|Testé via PSN|Über PSN getestet|مُجرّب عبر PSN
As {}.|En tant que {}.|Als {}.|باسم {}.
Sign in under Your PS5s, PlayStation account.|Connectez-vous dans Vos PS5, Compte PlayStation.|Melde dich unter Deine PS5s, PlayStation-Konto an.|سجّل الدخول من أجهزة PS5 لديك، حساب PlayStation.
PSRelay has seen {} in rest mode on the network.|PSRelay a vu {} en mode repos sur le réseau.|PSRelay hat {} im Ruhemodus im Netz gesehen.|رأى PSRelay {} في وضع السكون على الشبكة.
Put {} in rest mode and leave this page open for a moment. If no tick comes, see What your PS5 needs.|Mettez {} en mode repos et laissez cette page ouverte un instant. Si rien ne se coche, voyez Ce qu'il faut à votre PS5.|Versetze {} in den Ruhemodus und lass diese Seite kurz offen. Kommt kein Haken, sieh unter Was deine PS5 braucht nach.|ضع {} في وضع السكون واترك هذه الصفحة مفتوحة لحظة. إن لم تظهر علامة، راجع «ما تحتاجه PS5».
It has worked through PSN before.|Cela a déjà marché via PSN.|Es hat über PSN schon geklappt.|نجح عبر PSN من قبل.
Under Your PS5s, set Connect to PSN and connect once, while you can still reach the PS5.|Dans Vos PS5, réglez Connecter sur PSN et connectez-vous une fois, tant que la PS5 est à portée de main.|Stelle unter Deine PS5s Verbinden auf PSN und verbinde dich einmal, solange du die PS5 erreichst.|من أجهزة PS5 لديك اضبط «اتصال» على PSN واتصل مرة ما دام الجهاز في متناولك.
Walk around with the laptop. The numbers follow.|Déplacez-vous avec l'ordinateur. Les chiffres suivent.|Geh mit dem Laptop umher. Die Werte folgen.|تجوّل بالكمبيوتر المحمول وستتغير الأرقام.
Reading…|Lecture…|Lese…|جارٍ القراءة…
Fixed|Corrigé|Behoben|إصلاح
New|Nouveau|Neu|جديد
What's new|Nouveautés|Neuigkeiten|ما الجديد
New in version 2.40|Nouveau dans la version 2.40|Neu in Version 2.40|الجديد في الإصدار 2.40
Page 1 of 3|Page 1 sur 3|Seite 1 von 3|الصفحة 1 من 3
See where it stopped|Voyez où ça s'est arrêté|Sieh, wo es hängt|شاهد أين توقف
When a connection fails, the picture shows which part to look at: this PC, your router, PSN or the PS5.|Quand une connexion échoue, l'image montre où regarder : ce PC, votre routeur, PSN ou la PS5.|Wenn eine Verbindung scheitert, zeigt das Bild, wo es liegt: dieser PC, dein Router, PSN oder die PS5.|عندما يفشل الاتصال تبيّن الصورة أين المشكلة: هذا الكمبيوتر أو جهاز التوجيه أو PSN أو PS5.
When a connection fails, the picture shows which part to look at: this TV, your router, PSN or the PS5.|Quand une connexion échoue, l'image montre où regarder : cette TV, votre routeur, PSN ou la PS5.|Wenn eine Verbindung scheitert, zeigt das Bild, wo es liegt: dieser Fernseher, dein Router, PSN oder die PS5.|عندما يفشل الاتصال تبيّن الصورة أين المشكلة: هذا التلفزيون أو جهاز التوجيه أو PSN أو PS5.
Try your controller first|Essayez d'abord votre manette|Probiere erst deinen Controller|جرّب وحدة التحكم أولًا
Settings, Controller and sound, Controller test. Press anything and it lights up.|Paramètres, Manette et son, Test de la manette. Appuyez sur n'importe quoi et ça s'allume.|Einstellungen, Controller und Ton, Controller-Test. Drücke irgendetwas und es leuchtet.|الإعدادات، وحدة التحكم والصوت، اختبار وحدة التحكم. اضغط أي شيء فيضيء.
Help with pictures|De l'aide en images|Hilfe mit Bildern|مساعدة بالصور
Settings, PSRelay, Help. Pick the picture that looks like your problem.|Paramètres, PSRelay, Aide. Choisissez l'image qui ressemble à votre problème.|Einstellungen, PSRelay, Hilfe. Wähle das Bild, das deinem Problem gleicht.|الإعدادات، PSRelay، المساعدة. اختر الصورة التي تشبه مشكلتك.
Where|Place|Platz|المكان
Size|Taille|Größe|الحجم
One line|Une ligne|Eine Zeile|سطر واحد
A list|Une liste|Eine Liste|قائمة
Small|Petit|Klein|صغير
Usual place|Place habituelle|Üblicher Platz|المكان المعتاد
Top left|En haut à gauche|Oben links|أعلى اليسار
Top right|En haut à droite|Oben rechts|أعلى اليمين
Bottom left|En bas à gauche|Unten links|أسفل اليسار
Bottom right|En bas à droite|Unten rechts|أسفل اليمين
Clock|Horloge|Uhr|الساعة
0 lost|0 perdue|0 verloren|0 مفقود
Leave at least one number.|Gardez au moins un chiffre.|Lass mindestens einen Wert an.|أبقِ رقمًا واحدًا على الأقل.
Five of the eight are yours. Pick a place, then what goes there.|Cinq des huit sont à vous. Choisissez une place, puis ce qui y va.|Fünf der acht gehören dir. Wähle einen Platz und dann, was dort hinkommt.|خمسة من الثمانية لك. اختر مكانًا ثم ما يوضع فيه.
Choose a button|Choisir un bouton|Taste wählen|اختر زرًا
Place 3 of 8|Place 3 sur 8|Platz 3 von 8|المكان 3 من 8
Here now|Ici|Jetzt hier|هنا الآن
Swaps with place 4|Échange avec la place 4|Tauscht mit Platz 4|يتبادل مع المكان 4
Quality: {}|Qualité : {}|Qualität: {}|الجودة: {}
Overlay: {}|Infos à l'écran : {}|Einblendung: {}|المعلومات على الشاشة: {}
Mark this: {}|Marquer : {}|Markieren: {}|تعليم اللحظة: {}
Sleep timer: {}|Minuterie : {}|Sleeptimer: {}|مؤقت النوم: {}
Microphone: {}|Micro : {}|Mikrofon: {}|الميكروفون: {}
Full screen: {}|Plein écran : {}|Vollbild: {}|ملء الشاشة: {}
Wi-Fi mode: {}|Mode Wi-Fi : {}|WLAN-Modus: {}|وضع Wi-Fi: {}
Recovery: {}|Masquage des défauts : {}|Fehler verdecken: {}|إخفاء العيوب: {}
Sound: {}|Son : {}|Ton: {}|الصوت: {}
Frame rate: {}|Fréquence d'images : {}|Bildrate: {}|معدل الإطارات: {}
Feel: {}|Sensation : {}|Spielgefühl: {}|الإحساس: {}
Lower bitrate by itself: {}|Baisser le débit tout seul : {}|Bitrate von selbst senken: {}|خفض معدل البت تلقائيًا: {}
Balanced, High or Best, in one press|Équilibré, Élevée ou Optimale, en un appui|Ausgewogen, Hoch oder Beste, mit einem Druck|متوازن أو عالية أو الأفضل بضغطة واحدة
balanced, High or Best, in one press.|équilibré, élevée ou optimale, en un appui.|ausgewogen, hoch oder beste, mit einem Druck.|متوازن أو عالية أو الأفضل بضغطة واحدة.
live numbers over the game.|des chiffres en direct sur le jeu.|Live-Werte über dem Spiel.|أرقام مباشرة فوق اللعبة.
Marks this moment on the stream's graph|Marque ce moment sur le graphique du stream|Markiert diesen Moment im Diagramm des Streams|يعلّم هذه اللحظة على رسم البث
marks this moment on the stream's graph.|marque ce moment sur le graphique du stream.|markiert diesen Moment im Diagramm des Streams.|يعلّم هذه اللحظة على رسم البث.
Ends the stream in 30, 60 or 90 minutes, and asks first|Termine le stream dans 30, 60 ou 90 minutes, en demandant avant|Beendet den Stream in 30, 60 oder 90 Minuten und fragt vorher|ينهي البث بعد 30 أو 60 أو 90 دقيقة ويسأل أولًا
ends the stream in 30, 60 or 90 minutes, and asks first.|termine le stream dans 30, 60 ou 90 minutes, en demandant avant.|beendet den Stream in 30, 60 oder 90 Minuten und fragt vorher.|ينهي البث بعد 30 أو 60 أو 90 دقيقة ويسأل أولًا.
Mutes and unmutes you|Coupe et rouvre votre micro|Schaltet dich stumm und wieder an|يكتم صوتك ويعيده
mutes and unmutes you.|coupe et rouvre votre micro.|schaltet dich stumm und wieder an.|يكتم صوتك ويعيده.
The whole screen or a window|Tout l'écran ou une fenêtre|Ganzer Bildschirm oder ein Fenster|الشاشة كلها أو نافذة
the whole screen or a window.|tout l'écran ou une fenêtre.|ganzer Bildschirm oder ein Fenster.|الشاشة كلها أو نافذة.
Pauses Wi-Fi scans while you play|Suspend les recherches Wi-Fi pendant le jeu|Hält die WLAN-Suche beim Spielen an|يوقف فحص Wi-Fi أثناء اللعب
pauses Wi-Fi scans while you play.|suspend les recherches Wi-Fi pendant le jeu.|hält die WLAN-Suche beim Spielen an.|يوقف فحص Wi-Fi أثناء اللعب.
hides glitches by keeping the last good picture.|masque les défauts en gardant la dernière bonne image.|verdeckt Fehler, indem das letzte gute Bild bleibt.|يخفي العيوب بإبقاء آخر صورة سليمة.
Plays on the next speaker, headphones or controller|Passe au haut-parleur, casque ou manette suivant|Wechselt zu Lautsprecher, Kopfhörer oder Controller|ينقل الصوت إلى مكبر أو سماعة أو وحدة تحكم
plays on the next speaker, headphones or controller.|passe au haut-parleur, casque ou manette suivant.|wechselt zu Lautsprecher, Kopfhörer oder Controller.|ينقل الصوت إلى مكبر أو سماعة أو وحدة تحكم.
Free and open source, under the AGPL-3.0. Not made by, or connected to, Sony.|Gratuit et open source, sous AGPL-3.0. Sans lien avec Sony.|Kostenlos und quelloffen, unter AGPL-3.0. Nicht von Sony und nicht mit Sony verbunden.|مجاني ومفتوح المصدر برخصة AGPL-3.0. ليس من Sony ولا مرتبطًا بها.
Built with|Construit avec|Gebaut mit|بُني باستخدام
chiaki-ng and Chiaki|chiaki-ng et Chiaki|chiaki-ng und Chiaki|chiaki-ng وChiaki
LGPL and GPL|LGPL et GPL|LGPL und GPL|LGPL وGPL
Open the project page|Ouvrir la page du projet|Projektseite öffnen|فتح صفحة المشروع
Look, updates and help|Apparence, mises à jour et aide|Aussehen, Updates und Hilfe|المظهر والتحديثات والمساعدة
{}, Settings|{}, Paramètres|{}, Einstellungen|{}، الإعدادات
Any button counts, the D-pad and shoulders too.|Tous les boutons comptent, la croix et les gâchettes aussi.|Jede Taste zählt, auch Steuerkreuz und Schultertasten.|كل زر يُحسب، ومنها الأسهم والأزرار العلوية.
Any button counts, the D-pad and shoulders too. The remote's Back button leaves.|Tous les boutons comptent, la croix et les gâchettes aussi. Le bouton Retour de la télécommande quitte.|Jede Taste zählt, auch Steuerkreuz und Schultertasten. Zurück auf der Fernbedienung verlässt die Seite.|كل زر يُحسب، ومنها الأسهم والأزرار العلوية. زر الرجوع في جهاز التحكم عن بعد يخرج.
All of them work in a stream, as one player.|Toutes marchent pendant un stream, comme un seul joueur.|Alle gehen im Stream, als ein Spieler.|كلها تعمل أثناء البث كلاعب واحد.
Used last|Utilisée en dernier|Zuletzt benutzt|آخر ما استُخدم
Let go of both sticks for a second to see where they rest.|Lâchez les deux sticks une seconde pour voir où ils reposent.|Lass beide Sticks kurz los, um zu sehen, wo sie ruhen.|اترك العصوين ثانية لترى موضع راحتهما.
Both sticks rest in the middle.|Les deux sticks reposent au milieu.|Beide Sticks ruhen in der Mitte.|العصوان في الوسط عند الراحة.
A stick rests 6% off the middle. Your rest zone of 8% hides it.|Un stick repose à 6 % du milieu. Votre zone de repos de 8 % le masque.|Ein Stick ruht 6 % neben der Mitte. Deine Ruhezone von 8 % verdeckt es.|عصا تستقر على بعد 6% من الوسط. منطقة الراحة 8% تخفي ذلك.
A stick rests 6% off the middle. Set Stick rest zone to 8% to hide it.|Un stick repose à 6 % du milieu. Réglez Zone de repos des sticks sur 8 % pour le masquer.|Ein Stick ruht 6 % neben der Mitte. Stelle Ruhezone der Sticks auf 8 %, um es zu verdecken.|عصا تستقر على بعد 6% من الوسط. اضبط منطقة راحة العصا على 8% لإخفاء ذلك.
40%, rests at 6%|40 %, repos à 6 %|40 %, ruht bei 6 %|40%، الراحة عند 6%
Left stick|Stick gauche|Linker Stick|العصا اليسرى
Right stick|Stick droit|Rechter Stick|العصا اليمنى
Connect a controller first.|Connectez d'abord une manette.|Verbinde zuerst einen Controller.|وصّل وحدة تحكم أولًا.
Finish your stream first.|Terminez d'abord votre stream.|Beende zuerst deinen Stream.|أنهِ البث أولًا.
The controller was disconnected.|La manette a été déconnectée.|Der Controller wurde getrennt.|انقطعت وحدة التحكم.
Press anything|Appuyez sur n'importe quoi|Drücke irgendetwas|اضغط أي شيء
Say something.|Dites quelque chose.|Sag etwas.|قل شيئًا.
Nothing is recorded or sent. In a stream you still start muted, unless you changed that.|Rien n'est enregistré ni envoyé. Dans un stream, vous démarrez micro coupé, sauf si vous l'avez changé.|Nichts wird aufgenommen oder gesendet. Im Stream startest du stumm, außer du hast das geändert.|لا يُسجَّل شيء ولا يُرسل. يبدأ البث وأنت مكتوم ما لم تغيّر ذلك.
Nothing heard. Check the mic isn't muted in Windows, or on the controller.|Rien entendu. Vérifiez que le micro n'est pas coupé dans Windows ou sur la manette.|Nichts gehört. Prüfe, ob das Mikrofon in Windows oder am Controller stumm ist.|لم يُسمع شيء. تأكد أن الميكروفون غير مكتوم في Windows أو على وحدة التحكم.
Very quiet. Move closer, or raise the level in Windows' sound settings.|Très faible. Rapprochez-vous ou montez le niveau dans les paramètres de son de Windows.|Sehr leise. Geh näher heran oder erhöhe den Pegel in Windows.|الصوت خافت جدًا. اقترب أو ارفع المستوى من إعدادات الصوت في Windows.
PSRelay hears you.|PSRelay vous entend.|PSRelay hört dich.|PSRelay يسمعك.
Windows' default microphone|Micro par défaut de Windows|Standardmikrofon von Windows|ميكروفون Windows الافتراضي
Windows found no microphone PSRelay can use. Check Windows' Settings, Privacy, Microphone.|Windows n'a trouvé aucun micro utilisable. Voyez Paramètres de Windows, Confidentialité, Microphone.|Windows fand kein nutzbares Mikrofon. Prüfe in Windows Einstellungen, Datenschutz, Mikrofon.|لم يجد Windows ميكروفونًا يمكن استخدامه. راجع إعدادات Windows، الخصوصية، الميكروفون.
Cross|Croix|Kreuz|إكس
Circle|Rond|Kreis|الدائرة
Square|Carré|Quadrat|المربع
Triangle|Triangle|Dreieck|المثلث
Up|Haut|Hoch|أعلى
Down|Bas|Runter|أسفل
Left|Gauche|Links|يسار
Right|Droite|Rechts|يمين
Options|Options|Options|Options
Create|Create|Create|Create
Touchpad|Pavé tactile|Touchpad|لوحة اللمس
D-pad|Croix directionnelle|Steuerkreuz|أزرار الأسهم
Face buttons|Boutons d'action|Aktionstasten|أزرار الأفعال
Shoulders|Gâchettes|Schultertasten|الأزرار العلوية
Sticks|Sticks|Sticks|العصوان
Button|Bouton|Taste|الزر
Sends|Envoie|Sendet|يرسل
{} sends {}|{} envoie {}|{} sendet {}|{} يرسل {}
{} sends {} now.|{} envoie maintenant {}.|{} sendet jetzt {}.|{} يرسل الآن {}.
Kept by the TV|Gardé par la TV|Gehört dem Fernseher|محجوز للتلفزيون
Not a button on TV|Pas un bouton sur TV|Am Fernseher keine Taste|ليس زرًا على التلفزيون
{}, Kept by the TV|{}, gardé par la TV|{}, gehört dem Fernseher|{}، محجوز للتلفزيون
{}, Not a button on TV|{}, pas un bouton sur TV|{}, am Fernseher keine Taste|{}، ليس زرًا على التلفزيون
{}, default layout|{}, attribution d'origine|{}, Standardbelegung|{}، التوزيع الأصلي
Find a button|Trouver un bouton|Taste finden|إيجاد زر
Pick a button|Choisissez un bouton|Wähle eine Taste|اختر زرًا
Press the button you want to change|Appuyez sur le bouton à changer|Drücke die Taste, die du ändern willst|اضغط الزر الذي تريد تغييره
Square, then press the button you want to change.|Carré, puis appuyez sur le bouton à changer.|Quadrat, dann drücke die Taste, die du ändern willst.|المربع، ثم اضغط الزر الذي تريد تغييره.
Cross chooses what it sends. Square finds another button.|Croix choisit ce qu'il envoie. Carré trouve un autre bouton.|Kreuz wählt, was sie sendet. Quadrat findet eine andere Taste.|إكس يختار ما يرسله. المربع يجد زرًا آخر.
Connect the controller you want to set up|Connectez la manette à régler|Verbinde den Controller, den du einrichten willst|وصّل وحدة التحكم التي تريد ضبطها
Plug it in or pair it with Bluetooth, then set it up here.|Branchez-la ou associez-la en Bluetooth, puis réglez-la ici.|Stecke ihn ein oder kopple ihn per Bluetooth und richte ihn hier ein.|صلها بالكابل أو أقرنها عبر Bluetooth ثم اضبطها هنا.
Restore the default layout?|Rétablir l'attribution d'origine ?|Standardbelegung wiederherstellen?|هل تريد استعادة التوزيع الأصلي؟
Every button on this controller goes back to its own job.|Chaque bouton de cette manette reprend son rôle.|Jede Taste dieses Controllers bekommt ihre Aufgabe zurück.|يعود كل زر في وحدة التحكم إلى وظيفته.
Default layout restored|Attribution d'origine rétablie|Standardbelegung wiederhergestellt|تمت استعادة التوزيع الأصلي
PS belongs to the TV, so it can't change here. Press another button.|PS appartient à la TV et ne peut pas changer ici. Appuyez sur un autre bouton.|PS gehört dem Fernseher und lässt sich hier nicht ändern. Drücke eine andere Taste.|زر PS يخص التلفزيون ولا يمكن تغييره هنا. اضغط زرًا آخر.
PS stays as it is, so it always reaches the PS5. Press another button.|PS reste tel quel, pour toujours atteindre la PS5. Appuyez sur un autre bouton.|PS bleibt, wie sie ist, damit sie immer die PS5 erreicht. Drücke eine andere Taste.|يبقى زر PS كما هو ليصل دائمًا إلى PS5. اضغط زرًا آخر.
PSRelay can't change that input. Press another button.|PSRelay ne peut pas changer cette commande. Appuyez sur un autre bouton.|PSRelay kann diese Eingabe nicht ändern. Drücke eine andere Taste.|لا يستطيع PSRelay تغيير هذا المدخل. اضغط زرًا آخر.
What should {} send?|Que doit envoyer {} ?|Was soll {} senden?|ماذا يجب أن يرسل {}؟
{} takes {}'s old job, so nothing is lost.|{} prend l'ancien rôle de {}, rien n'est perdu.|{} übernimmt die alte Aufgabe von {}, nichts geht verloren.|{} يأخذ وظيفة {} السابقة فلا يضيع شيء.
{} sends this now.|{} l'envoie maintenant.|{} sendet das jetzt.|{} يرسل هذا الآن.
No button sends {} then.|Aucun bouton n'enverra {}.|Dann sendet keine Taste {}.|لن يرسل أي زر {} عندها.
{} is back to its own job|{} a repris son rôle|{} hat wieder ihre Aufgabe|عاد {} إلى وظيفته
Sign in with your phone|Se connecter avec votre téléphone|Mit dem Handy anmelden|تسجيل الدخول بهاتفك
Scan the code with your phone's camera|Scannez le code avec l'appareil photo du téléphone|Scanne den Code mit der Handykamera|امسح الرمز بكاميرا هاتفك
Sign in on Sony's page|Connectez-vous sur la page de Sony|Melde dich auf Sonys Seite an|سجّل الدخول في صفحة Sony
Copy the address Sony ends on, and paste it in|Copiez l'adresse finale de Sony et collez-la|Kopiere die Adresse, auf der Sony endet, und füge sie ein|انسخ العنوان الذي تنتهي عنده صفحة Sony والصقه
Signing in…|Connexion…|Anmeldung…|جارٍ تسجيل الدخول…
Your phone opened the page.|Votre téléphone a ouvert la page.|Dein Handy hat die Seite geöffnet.|فتح هاتفك الصفحة.
Your phone must be on the same Wi-Fi as this TV. Your password goes only to Sony. PSRelay carries on by itself once you paste the address.|Votre téléphone doit être sur le même Wi-Fi que cette TV. Votre mot de passe ne va qu'à Sony. PSRelay continue tout seul une fois l'adresse collée.|Dein Handy muss im selben WLAN wie dieser Fernseher sein. Dein Passwort geht nur an Sony. PSRelay macht von selbst weiter, sobald du die Adresse einfügst.|يجب أن يكون هاتفك على شبكة Wi-Fi نفسها مثل التلفزيون. كلمة مرورك تذهب إلى Sony فقط. يكمل PSRelay وحده بعد لصق العنوان.
Sign in on this TV instead|Se connecter plutôt sur cette TV|Stattdessen am Fernseher anmelden|تسجيل الدخول على التلفزيون بدلًا من ذلك
Signed in to PlayStation Network. PSRelay keeps your account ID and an encrypted sign-in for this Windows account. It never sees your password.|Connecté au PlayStation Network. PSRelay garde votre identifiant de compte et une connexion chiffrée pour ce compte Windows. Il ne voit jamais votre mot de passe.|Beim PlayStation Network angemeldet. PSRelay behält deine Konto-ID und eine verschlüsselte Anmeldung für dieses Windows-Konto. Dein Passwort sieht es nie.|تم الدخول إلى PlayStation Network. يحتفظ PSRelay بمعرّف حسابك وبتسجيل دخول مشفّر لحساب Windows هذا، ولا يرى كلمة مرورك أبدًا.
Account ID (used for pairing)|Identifiant de compte (pour l'association)|Konto-ID (zum Koppeln)|معرّف الحساب (للإقران)
Account ID|Identifiant de compte|Konto-ID|معرّف الحساب
Copy account ID|Copier l'identifiant|Konto-ID kopieren|نسخ معرّف الحساب
Account ID copied|Identifiant copié|Konto-ID kopiert|نُسخ معرّف الحساب
Couldn't copy. Select the ID above instead.|Copie impossible. Sélectionnez l'identifiant ci-dessus.|Kopieren ging nicht. Markiere stattdessen die ID oben.|تعذر النسخ. حدد المعرّف أعلاه.
Couldn't copy|Copie impossible|Kopieren ging nicht|تعذر النسخ
Sign out|Se déconnecter|Abmelden|تسجيل الخروج
Sign out of PlayStation Network?|Se déconnecter du PlayStation Network ?|Vom PlayStation Network abmelden?|تسجيل الخروج من PlayStation Network؟
To play through PSN or pair a PS5 again, you'll sign in again on Sony's page.|Pour jouer via PSN ou associer une PS5, il faudra vous reconnecter sur la page de Sony.|Um über PSN zu spielen oder wieder zu koppeln, meldest du dich erneut auf Sonys Seite an.|للعب عبر PSN أو إقران PS5 مجددًا ستسجل الدخول ثانية في صفحة Sony.
Signed out of PlayStation Network|Déconnecté du PlayStation Network|Vom PlayStation Network abgemeldet|تم الخروج من PlayStation Network
Open sign-in|Ouvrir la connexion|Anmeldung öffnen|فتح تسجيل الدخول
Sign in on Sony's page. PSRelay finishes by itself.|Connectez-vous sur la page de Sony. PSRelay termine tout seul.|Melde dich auf Sonys Seite an. PSRelay macht den Rest.|سجّل الدخول في صفحة Sony، ويكمل PSRelay وحده.
Sign in on Sony's page. PSRelay carries on by itself.|Connectez-vous sur la page de Sony. PSRelay continue tout seul.|Melde dich auf Sonys Seite an. PSRelay macht von selbst weiter.|سجّل الدخول في صفحة Sony، ويكمل PSRelay وحده.
Find your PS5|Trouver votre PS5|PS5 finden|إيجاد PS5
Link code|Code d'association|Kopplungscode|رمز الإقران
Pair|Associer|Koppeln|إقران
Pair again|Associer à nouveau|Neu koppeln|إقران مجددًا
Testing this PC and its connection for the quality that fits…|Test de ce PC et de sa connexion pour trouver la bonne qualité…|PC und Verbindung werden für die passende Qualität getestet…|جارٍ اختبار هذا الكمبيوتر واتصاله لاختيار الجودة المناسبة…
Chosen for this PC: up to 40 Mbps at 1080p. Change it any time under Settings, Picture.|Choisi pour ce PC : jusqu'à 40 Mbps en 1080p. À changer à tout moment dans Paramètres, Image.|Für diesen PC gewählt: bis zu 40 Mbps bei 1080p. Jederzeit unter Einstellungen, Bild änderbar.|اختير لهذا الكمبيوتر: حتى 40 Mbps بدقة 1080p. غيّره في أي وقت من الإعدادات، الصورة.
Pairing with a link code adds 2 steps|L'association par code ajoute 2 étapes|Koppeln mit Code braucht 2 Schritte mehr|الإقران بالرمز يضيف 2 من الخطوات
Sign in to PlayStation Network|Se connecter au PlayStation Network|Beim PlayStation Network anmelden|تسجيل الدخول إلى PlayStation Network
Recommended. With your PSN account, PSRelay pairs your PS5 by itself and you can also play it away from home. You sign in once, on Sony's own page; PSRelay never sees your password.|Recommandé. Avec votre compte PSN, PSRelay associe votre PS5 tout seul et vous pouvez aussi jouer ailleurs. Vous vous connectez une fois, sur la page de Sony ; PSRelay ne voit jamais votre mot de passe.|Empfohlen. Mit deinem PSN-Konto koppelt PSRelay deine PS5 von selbst, und du kannst auch unterwegs spielen. Du meldest dich einmal auf Sonys eigener Seite an; PSRelay sieht dein Passwort nie.|موصى به. بحساب PSN يقرن PSRelay جهازك وحده ويمكنك اللعب خارج المنزل أيضًا. تسجل الدخول مرة واحدة في صفحة Sony نفسها، ولا يرى PSRelay كلمة مرورك أبدًا.
Use a link code instead|Utiliser plutôt un code|Stattdessen einen Code nutzen|استخدام رمز بدلًا من ذلك
What happens next|La suite|Was als Nächstes passiert|ما يحدث بعد ذلك
Sony's sign-in page opens|La page de connexion de Sony s'ouvre|Sonys Anmeldeseite öffnet sich|تفتح صفحة تسجيل الدخول من Sony
PSRelay lists the PS5s on your account|PSRelay liste les PS5 de votre compte|PSRelay zeigt die PS5s deines Kontos|يعرض PSRelay أجهزة PS5 في حسابك
Pick one, and it's paired|Choisissez-en une, et elle est associée|Wähle eine, und sie ist gekoppelt|اختر واحدًا فيُقرن
The pairing helper is missing|L'outil d'association manque|Die Kopplungshilfe fehlt|أداة الإقران مفقودة
PSRelay pairs PS5s with its built-in chiaki-ng, which isn't in this copy. That usually means the zip was only partly extracted.|PSRelay associe les PS5 avec chiaki-ng intégré, absent de cette copie. Le zip n'a sans doute été extrait qu'en partie.|PSRelay koppelt mit dem eingebauten chiaki-ng, das hier fehlt. Meist wurde die ZIP nur teilweise entpackt.|يقرن PSRelay أجهزة PS5 بأداة chiaki-ng المدمجة، وهي غير موجودة في هذه النسخة. غالبًا لم يُستخرج ملف zip كاملًا.
Extract the whole PSRelay zip again, or point PSRelay at a chiaki-ng folder under Your PS5s, Pairing helper.|Extrayez à nouveau tout le zip de PSRelay, ou indiquez un dossier chiaki-ng dans Vos PS5, Outil d'association.|Entpacke die ganze PSRelay-ZIP erneut oder gib unter Deine PS5s, Kopplungshilfe einen chiaki-ng-Ordner an.|استخرج ملف PSRelay كاملًا مجددًا، أو حدد مجلد chiaki-ng من أجهزة PS5 لديك، أداة الإقران.
Check again|Vérifier à nouveau|Erneut prüfen|تحقق مجددًا
Choose your PS5|Choisissez votre PS5|Wähle deine PS5|اختر PS5
Looking for PS5s on your network…|Recherche de PS5 sur votre réseau…|Suche nach PS5s in deinem Netz…|جارٍ البحث عن أجهزة PS5 على شبكتك…
PS5s on your PSN account can be added from anywhere, without a code.|Les PS5 de votre compte PSN peuvent être ajoutées de partout, sans code.|PS5s deines PSN-Kontos lassen sich von überall ohne Code hinzufügen.|يمكن إضافة أجهزة PS5 من حساب PSN من أي مكان دون رمز.
Enter IP address|Saisir l'adresse IP|IP-Adresse eingeben|إدخال عنوان IP
Type its address|Saisir son adresse|Adresse eingeben|كتابة عنوانه
PS5: Settings → Network → Connection Status|PS5 : Paramètres → Réseau → État de la connexion|PS5: Einstellungen → Netzwerk → Verbindungsstatus|PS5: الإعدادات ← الشبكة ← حالة الاتصال
On your PS5, open these one after another. It then shows an 8-digit code.|Sur votre PS5, ouvrez ceci l'un après l'autre. Un code à 8 chiffres s'affiche.|Öffne das an der PS5 nacheinander. Dann zeigt sie einen 8-stelligen Code.|افتح هذه على PS5 واحدة تلو الأخرى، فيظهر رمز من 8 أرقام.
Then type the code your PS5 shows|Puis saisissez le code affiché par la PS5|Dann gib den Code ein, den die PS5 zeigt|ثم اكتب الرمز الذي تعرضه PS5
Code shown on your PS5|Code affiché sur votre PS5|Code auf deiner PS5|الرمز الظاهر على PS5
Code|Code|Code|الرمز
Sign in with PSN|Se connecter avec PSN|Mit PSN anmelden|الدخول عبر PSN
Your PSN account is already filled in there, because you're signed in. Just the code is needed.|Votre compte PSN y est déjà, car vous êtes connecté. Il ne manque que le code.|Dein PSN-Konto ist dort schon eingetragen, weil du angemeldet bist. Es fehlt nur der Code.|حساب PSN مُدخل هناك لأنك سجلت الدخول. يلزم الرمز فقط.
You're all set. {} is on your home screen.|C'est prêt. {} est sur votre écran d'accueil.|Alles fertig. {} ist auf deiner Startseite.|كل شيء جاهز. {} على شاشتك الرئيسية.
Still not found.|Toujours introuvable.|Immer noch nicht gefunden.|لم يُعثر عليه بعد.
If it isn't found|Si elle n'est pas trouvée|Wenn sie nicht gefunden wird|إن لم يُعثر عليه
Not found yet|Pas encore trouvée|Noch nicht gefunden|لم يُعثر عليه بعد
{} is already paired|{} est déjà associée|{} ist schon gekoppelt|{} مقرن بالفعل
It's on your home screen, ready to play. Pair it again only if connecting stopped working, for example after resetting your PS5.|Elle est sur votre écran d'accueil, prête à jouer. Ne l'associez à nouveau que si la connexion ne marche plus, par exemple après une réinitialisation.|Sie ist auf deiner Startseite und spielbereit. Kopple sie nur neu, wenn das Verbinden nicht mehr klappt, etwa nach einem Zurücksetzen.|هو على شاشتك الرئيسية وجاهز للعب. أقرنه مجددًا فقط إن توقف الاتصال، مثلًا بعد إعادة ضبط PS5.
Turn on Remote Play on {}: Settings → System → Remote Play.|Activez la lecture à distance sur {} : Paramètres → Système → Lecture à distance.|Schalte Remote Play auf {} ein: Einstellungen → System → Remote Play.|شغّل اللعب عن بُعد على {}: الإعدادات ← النظام ← اللعب عن بُعد.
Remove {}?|Supprimer {} ?|{} entfernen?|هل تريد إزالة {}؟
To play on it from {} again, you'll need to add it again.|Pour y rejouer depuis {}, il faudra l'ajouter à nouveau.|Um wieder darauf zu spielen, musst du sie neu hinzufügen.|للعب عليه من {} مجددًا ستحتاج إلى إضافته ثانية.
Restore default settings?|Rétablir les paramètres d'origine ?|Standardeinstellungen wiederherstellen?|هل تريد استعادة الإعدادات الأصلية؟
Streaming and reconnect settings go back to how they were when PSRelay was installed. Your PS5s, PSN sign-in, button mapping and appearance stay as they are.|Les paramètres de stream et de reconnexion reviennent à l'origine. Vos PS5, la connexion PSN, les boutons et l'apparence ne changent pas.|Stream- und Verbindungseinstellungen gehen auf den Anfang zurück. PS5s, PSN-Anmeldung, Tastenbelegung und Aussehen bleiben.|تعود إعدادات البث وإعادة الاتصال إلى أصلها. تبقى أجهزة PS5 ودخول PSN وتخصيص الأزرار والمظهر كما هي.
Couldn't restore the defaults.|Impossible de rétablir les paramètres.|Zurücksetzen ging nicht.|تعذرت استعادة الإعدادات.
Default settings restored. Square puts yours back.|Paramètres d'origine rétablis. Carré remet les vôtres.|Standardeinstellungen wiederhergestellt. Quadrat holt deine zurück.|تمت استعادة الإعدادات الأصلية. زر المربع يعيد إعداداتك.
Stream logs will be shared after each stream.|Les journaux seront partagés après chaque stream.|Protokolle werden nach jedem Stream geteilt.|ستُشارك السجلات بعد كل بث.
Stream logs won't be shared, and any still waiting were deleted.|Les journaux ne seront pas partagés, et ceux en attente ont été supprimés.|Protokolle werden nicht geteilt, wartende wurden gelöscht.|لن تُشارك السجلات، وحُذفت المنتظرة منها.
Stream logs|Journaux de stream|Stream-Protokolle|سجلات البث
After your first stream|Après votre premier stream|Nach deinem ersten Stream|بعد أول بث لك
Share anonymous stream logs?|Partager des journaux anonymes ?|Anonyme Protokolle teilen?|هل تريد مشاركة سجلات بث مجهولة؟
If you share them, PSRelay sends each stream's logs to its developer after the stream ends, so freezes, drops and slow connects can be studied and fixed.|Si vous les partagez, PSRelay envoie les journaux de chaque stream à son développeur une fois terminé, pour étudier et corriger les blocages, coupures et connexions lentes.|Wenn du sie teilst, sendet PSRelay nach jedem Stream die Protokolle an den Entwickler, damit Aussetzer, Abbrüche und langsames Verbinden untersucht und behoben werden.|إن شاركتها يرسل PSRelay سجلات كل بث إلى مطوّره بعد انتهائه، لدراسة التجمد والانقطاع وبطء الاتصال وإصلاحها.
What's sent|Ce qui est envoyé|Was gesendet wird|ما يُرسل
Never sent|Jamais envoyé|Nie gesendet|ما لا يُرسل أبدًا
How the stream went: frame rate, bitrate, lost packets, round trip, reconnects and why it ended|Comment le stream s'est passé : images, débit, paquets perdus, délai, reconnexions et raison de la fin|Wie der Stream lief: Bildrate, Bitrate, verlorene Pakete, Laufzeit, Wiederverbinden und warum er endete|كيف سار البث: معدل الإطارات ومعدل البت والحزم المفقودة وزمن الرحلة وإعادة الاتصال وسبب الانتهاء
This {}'s hardware, network type (cable or Wi-Fi) and {} version|Le matériel, le type de réseau (câble ou Wi-Fi) et la version de {2}|Hardware, Netzwerkart (Kabel oder WLAN) und {2}-Version|العتاد ونوع الشبكة (كابل أو Wi-Fi) وإصدار {2}
The app's technical log lines from that stream and, if it crashed, where in the code (never a copy of its memory)|Les lignes techniques du stream et, en cas de plantage, l'endroit dans le code (jamais une copie de la mémoire)|Technische Protokollzeilen des Streams und bei einem Absturz die Stelle im Code (nie eine Kopie des Speichers)|السطور التقنية لذلك البث، وعند التعطل موضعه في الشيفرة (وليس نسخة من الذاكرة أبدًا)
Your PSN account, sign-in tokens and PS5 keys|Votre compte PSN, les jetons de connexion et les clés de PS5|Dein PSN-Konto, Anmeldetoken und PS5-Schlüssel|حساب PSN ورموز الدخول ومفاتيح PS5
IP addresses, MAC addresses and email addresses|Les adresses IP, MAC et e-mail|IP-, MAC- und E-Mail-Adressen|عناوين IP وMAC والبريد الإلكتروني
When and where|Quand et où|Wann und wohin|متى وأين
After a stream ends. Never while you're streaming|Après la fin d'un stream. Jamais pendant|Nach dem Ende eines Streams. Nie währenddessen|بعد انتهاء البث. ليس أثناءه أبدًا
A GitHub repository kept by PSRelay's developer. Its upload key is inside the app, so someone who takes the app apart could read these logs too|Un dépôt GitHub tenu par le développeur de PSRelay. Sa clé d'envoi est dans l'application, donc quelqu'un qui la démonte pourrait aussi lire ces journaux|Ein GitHub-Repository des PSRelay-Entwicklers. Der Schlüssel steckt in der App, wer sie zerlegt, könnte diese Protokolle also auch lesen|مستودع GitHub يديره مطوّر PSRelay. مفتاح الرفع داخل التطبيق، لذلك قد يستطيع من يفككه قراءة هذه السجلات أيضًا
This {} is known only by a random ID|Cet appareil n'est connu que par un identifiant aléatoire|Dieses Gerät ist nur unter einer Zufalls-ID bekannt|لا يُعرف هذا الجهاز إلا بمعرّف عشوائي
PSRelay works the same either way. You can change this any time in Settings, PSRelay.|PSRelay marche pareil dans les deux cas. Vous pouvez changer cela à tout moment dans Paramètres, PSRelay.|PSRelay funktioniert in beiden Fällen gleich. Jederzeit unter Einstellungen, PSRelay änderbar.|يعمل PSRelay بالطريقة نفسها في الحالتين. يمكنك تغيير ذلك في أي وقت من الإعدادات، PSRelay.
Share|Partager|Teilen|مشاركة
Share logs|Partager|Teilen|مشاركة
Don't share|Ne pas partager|Nicht teilen|عدم المشاركة
Couldn't save your answer. Try again.|Votre réponse n'a pas été enregistrée. Réessayez.|Deine Antwort wurde nicht gespeichert. Versuche es nochmal.|تعذر حفظ إجابتك. حاول مجددًا.
PSRelay wakes it from rest mode if it's asleep. You can turn this off in Settings, PSRelay.|PSRelay la réveille si elle est en mode repos. À désactiver dans Paramètres, PSRelay.|PSRelay weckt sie aus dem Ruhemodus. Abschaltbar unter Einstellungen, PSRelay.|يوقظه PSRelay إن كان في وضع السكون. يمكنك إيقاف ذلك من الإعدادات، PSRelay.
Checking…|Vérification…|Prüfe…|جارٍ التحقق…
Up to date|À jour|Aktuell|محدّث
Downloading 42%|Téléchargement 42 %|Lade 42 %|جارٍ التنزيل 42%
Installing…|Installation…|Installiere…|جارٍ التثبيت…
Restarting…|Redémarrage…|Starte neu…|جارٍ إعادة التشغيل…
Couldn't check|Vérification impossible|Prüfen ging nicht|تعذر التحقق
is ready to install. You have v2.40.|est prête à installer. Vous avez la v2.40.|ist bereit. Du hast v2.40.|جاهز للتثبيت. لديك الإصدار 2.40.
Android asks you to confirm the install. Your PS5s and settings are kept.|Android vous demande de confirmer l'installation. Vos PS5 et paramètres sont gardés.|Android bittet dich, die Installation zu bestätigen. PS5s und Einstellungen bleiben.|يطلب Android تأكيد التثبيت. تبقى أجهزة PS5 وإعداداتك.
PSRelay will close, install the update and reopen. Your PS5s and settings are kept.|PSRelay va se fermer, s'installer et se rouvrir. Vos PS5 et paramètres sont gardés.|PSRelay schließt, installiert das Update und öffnet sich wieder. PS5s und Einstellungen bleiben.|سيغلق PSRelay ويثبّت التحديث ثم يفتح من جديد. تبقى أجهزة PS5 وإعداداتك.
Install and restart|Installer et redémarrer|Installieren und neu starten|تثبيت وإعادة تشغيل
Install|Installer|Installieren|تثبيت
Checking GitHub for a newer version…|Recherche d'une nouvelle version sur GitHub…|Suche auf GitHub nach einer neueren Version…|جارٍ البحث عن إصدار أحدث على GitHub…
PSRelay v2.40 is available. Open Settings, PSRelay, Software update.|PSRelay v2.40 est disponible. Ouvrez Paramètres, PSRelay, Mise à jour.|PSRelay v2.40 ist da. Öffne Einstellungen, PSRelay, Software-Update.|الإصدار 2.40 من PSRelay متاح. افتح الإعدادات، PSRelay، تحديث البرنامج.
Updated to PSRelay v2.40.|PSRelay est passé en v2.40.|Auf PSRelay v2.40 aktualisiert.|حُدّث PSRelay إلى 2.40.
and 3 more|et 3 autres|und 3 weitere|و3 أخرى
Recommended settings for this PC|Paramètres conseillés pour ce PC|Empfohlene Einstellungen für diesen PC|الإعدادات المقترحة لهذا الكمبيوتر
Test this PC and connection?|Tester ce PC et la connexion ?|PC und Verbindung testen?|هل تريد اختبار هذا الكمبيوتر والاتصال؟
PSRelay will read your graphics card and processor models, which network adapter you're on (Wi-Fi band, signal and speed), and send 10 pings to {}. It takes a few seconds and changes no settings. The results stay on this PC.|PSRelay lira le modèle de votre carte graphique et de votre processeur, votre adaptateur réseau (bande, signal et vitesse) et enverra 10 pings à {}. Quelques secondes suffisent et aucun paramètre ne change. Les résultats restent sur ce PC.|PSRelay liest Grafikkarte, Prozessor und Netzwerkadapter (WLAN-Band, Signal, Tempo) aus und sendet 10 Pings an {}. Das dauert Sekunden und ändert keine Einstellungen. Die Ergebnisse bleiben auf diesem PC.|سيقرأ PSRelay طراز بطاقة الرسوميات والمعالج ومحوّل الشبكة (نطاق Wi-Fi والإشارة والسرعة) ويرسل 10 اختبارات إلى {}. يستغرق ثوانٍ ولا يغيّر أي إعداد. تبقى النتائج على هذا الكمبيوتر.
Start test|Lancer le test|Test starten|بدء الاختبار
Graphics chip and processor|Puce graphique et processeur|Grafikchip und Prozessor|شريحة الرسوميات والمعالج
Network adapter, band and signal|Adaptateur réseau, bande et signal|Netzwerkadapter, Band und Signal|محوّل الشبكة والنطاق والإشارة
10 pings to your PS5|10 pings vers votre PS5|10 Pings an deine PS5|10 اختبارات إلى PS5
The test couldn't run.|Le test n'a pas pu se faire.|Der Test ging nicht.|تعذر إجراء الاختبار.
Couldn't read|Illisible|Nicht lesbar|تعذرت القراءة
Graphics|Graphismes|Grafik|الرسوميات
Processor|Processeur|Prozessor|المعالج
Network|Réseau|Netzwerk|الشبكة
Unknown|Inconnu|Unbekannt|غير معروف
No reply from the PS5|Pas de réponse de la PS5|Keine Antwort der PS5|لا رد من PS5
Not measured (no PS5 added)|Non mesuré (aucune PS5 ajoutée)|Nicht gemessen (keine PS5)|لم يُقس (لا PS5 مضاف)
Resolution|Résolution|Auflösung|الدقة
Video codec|Codec vidéo|Videocodec|ترميز الفيديو
Apply|Appliquer|Übernehmen|تطبيق
Keep current|Garder les actuels|Aktuelle behalten|الإبقاء على الحالية
Recommended settings applied. They take effect on your next stream.|Paramètres conseillés appliqués. Ils comptent dès le prochain stream.|Empfohlene Einstellungen übernommen. Sie gelten ab dem nächsten Stream.|طُبّقت الإعدادات المقترحة وتسري من البث القادم.
Kept your current settings.|Vos paramètres actuels sont gardés.|Deine Einstellungen bleiben.|بقيت إعداداتك الحالية.
your PS5|votre PS5|deine PS5|PS5
Couldn't change the setting.|Impossible de changer le paramètre.|Einstellung ließ sich nicht ändern.|تعذر تغيير الإعداد.
Writing the diagnostics report…|Création du rapport de diagnostic…|Diagnosebericht wird geschrieben…|جارٍ كتابة تقرير التشخيص…
Saved to your Desktop ({}) and copied. Attach the file, or paste it into the chat.|Enregistré sur votre Bureau ({}) et copié. Joignez le fichier ou collez-le dans la discussion.|Auf dem Desktop gespeichert ({}) und kopiert. Hänge die Datei an oder füge sie in den Chat ein.|حُفظ على سطح المكتب ({}) ونُسخ. أرفق الملف أو الصقه في المحادثة.
Space|Espace|Leerzeichen|مسافة
Backspace|Effacer|Löschen|حذف
Enter|Entrée|Enter|إدخال
Delete|Supprimer|Entf|حذف
What the PS5 sends|Ce que la PS5 envoie|Was die PS5 sendet|ما ترسله PS5
On your screen|Sur votre écran|Auf deinem Bildschirm|على شاشتك
HEVC: less data, same picture|HEVC : moins de données, même image|HEVC: weniger Daten, gleiches Bild|HEVC: بيانات أقل والصورة نفسها
1080p to your screen's size|1080p à la taille de votre écran|1080p auf Bildschirmgröße|1080p إلى حجم شاشتك
1080p to 2K|1080p en 2K|1080p auf 2K|1080p إلى 2K
Grain stays|Le grain reste|Korn bleibt|تبقى الحبيبات
Grain clears|Le grain disparaît|Korn verschwindet|تزول الحبيبات
Lower for a while|Plus bas un moment|Eine Weile niedriger|أقل لبعض الوقت
All of it|Tout|Alles|كله
Some gets lost|Une partie se perd|Etwas geht verloren|يضيع بعضه
Always the same|Toujours pareil|Immer gleich|ثابت دائمًا
Windows keeps scanning|Windows continue de chercher|Windows sucht weiter|يواصل Windows الفحص
Scans paused|Recherches suspendues|Suche angehalten|توقف الفحص
PSRelay won't try again|PSRelay n'essaiera pas à nouveau|PSRelay versucht es nicht nochmal|لن يحاول PSRelay مجددًا
Glitches show|Les défauts se voient|Fehler sichtbar|تظهر العيوب
Hiding a glitch|Un défaut masqué|Fehler verdeckt|إخفاء عيب
Clean picture|Image propre|Sauberes Bild|صورة نظيفة
About 20 ms sooner, can tear|Environ 20 ms plus tôt, peut se déchirer|Etwa 20 ms früher, kann reißen|أسرع بنحو 20 مللي ثانية وقد تتمزق
No tearing|Pas de déchirure|Kein Reißen|دون تمزق
Straight to the screen|Droit à l'écran|Direkt auf den Schirm|مباشرة إلى الشاشة
Each waits its turn|Chacune attend son tour|Jedes wartet, bis es dran ist|كل صورة تنتظر دورها
Evenly spaced|Bien réparties|Gleichmäßig|بتباعد منتظم
As they arrive|Comme elles arrivent|Wie sie ankommen|كما تصل
One made in between|Une créée entre deux|Eins dazwischen erzeugt|إطار مضاف بينهما
Only the PS5's frames|Seulement celles de la PS5|Nur die Bilder der PS5|إطارات PS5 فقط
No picture|Pas d'image|Kein Bild|لا صورة
Playing|En jeu|Läuft|يعمل
Up to 30 seconds|Jusqu'à 30 secondes|Bis zu 30 Sekunden|حتى 30 ثانية
Browser|Navigateur|Browser|المتصفح
Updates|Mises à jour|Updates|التحديثات
Straight to the game|Directement au jeu|Direkt ins Spiel|مباشرة إلى اللعبة
Stays on home|Reste à l'accueil|Bleibt auf der Startseite|يبقى في الرئيسية
In a window|Dans une fenêtre|In einem Fenster|في نافذة
Fills the screen|Remplit l'écran|Füllt den Bildschirm|يملأ الشاشة
Things move|Tout bouge|Alles bewegt sich|الأشياء تتحرك
Things stay still|Tout reste immobile|Alles steht still|الأشياء ثابتة
Press to picture, timed|De l'appui à l'image, chronométré|Vom Druck zum Bild, gemessen|من الضغطة إلى الصورة بالتوقيت
Off: nothing is drawn|Non : rien n'est affiché|Aus: nichts wird gezeigt|إيقاف: لا يُرسم شيء
Looking for PS5s|Recherche de PS5|Suche PS5s|البحث عن PS5
Not looking|Pas de recherche|Keine Suche|لا بحث
Live from the start|Actif dès le début|Von Anfang an offen|مفتوح من البداية
Muted until you turn it on|Coupé jusqu'à ce que vous l'activiez|Stumm, bis du es anschaltest|مكتوم حتى تفعّله
Slowed down four times|Ralenti quatre fois|Vierfach verlangsamt|مبطأ أربع مرات
Most games, 60 fps|La plupart des jeux, 60 fps|Die meisten Spiele, 60 fps|معظم الألعاب، 60 إطارًا
Shooters, 60 fps|Tirs, 60 fps|Shooter, 60 fps|ألعاب التصويب، 60 إطارًا
Slower games, 60 fps|Jeux plus lents, 60 fps|Ruhigere Spiele, 60 fps|الألعاب الأبطأ، 60 إطارًا
Custom, 60 fps|Personnalisé, 60 fps|Eigene, 60 fps|مخصص، 60 إطارًا
Custom, 1080p|Personnalisé, 1080p|Eigene, 1080p|مخصص، 1080p
High, 1080p|Élevée, 1080p|Hoch, 1080p|عالية، 1080p
Balanced, 1080p|Équilibré, 1080p|Ausgewogen, 1080p|متوازن، 1080p
Best, 1080p|Optimale, 1080p|Beste, 1080p|الأفضل، 1080p
This PC is on a VPN, and a VPN can block the direct connection to your PS5|Ce PC utilise un VPN, et un VPN peut bloquer la connexion directe à votre PS5|Dieser PC nutzt ein VPN, und das kann die direkte Verbindung zur PS5 blockieren|هذا الكمبيوتر على VPN، وقد يمنع VPN الاتصال المباشر بـ PS5
Couldn't connect through your VPN|Connexion impossible à travers votre VPN|Verbindung über dein VPN nicht möglich|تعذر الاتصال عبر VPN
Turn the VPN off, then connect again.|Désactivez le VPN, puis reconnectez-vous.|Schalte das VPN aus und verbinde dich neu.|أوقف VPN ثم اتصل مجددًا.
Your PS5 is blocking Remote Play|Votre PS5 bloque la lecture à distance|Deine PS5 blockiert Remote Play|PS5 يمنع اللعب عن بُعد
Your PS5 won't let Remote Play show what's on its screen. Cloud games and some video apps are blocked|Votre PS5 ne laisse pas la lecture à distance montrer son écran. Les jeux en cloud et certaines applications vidéo sont bloqués|Deine PS5 lässt Remote Play nicht zeigen, was auf ihr läuft. Cloud-Spiele und manche Video-Apps sind gesperrt|لا يسمح PS5 للعب عن بُعد بعرض ما على شاشته. ألعاب السحابة وبعض تطبيقات الفيديو محظورة
Close the game or app on the PS5, then connect again.|Fermez le jeu ou l'application sur la PS5, puis reconnectez-vous.|Schließe das Spiel oder die App auf der PS5 und verbinde dich neu.|أغلق اللعبة أو التطبيق على PS5 ثم اتصل مجددًا.
You closed the stream window.|Vous avez fermé la fenêtre du stream.|Du hast das Stream-Fenster geschlossen.|أغلقت نافذة البث.
The PSN handshake with your PS5 didn't complete|L'échange PSN avec votre PS5 n'a pas abouti|Der PSN-Handschlag mit deiner PS5 kam nicht zustande|لم تكتمل مصافحة PSN مع PS5
PSN found your PS5, but its first reply over the new connection got lost. That's usually a brief network hiccup.|PSN a trouvé votre PS5, mais sa première réponse s'est perdue. C'est souvent un bref accroc du réseau.|PSN fand deine PS5, aber ihre erste Antwort ging verloren. Meist nur ein kurzer Aussetzer im Netz.|وجد PSN جهاز PS5 لكن رده الأول ضاع. غالبًا هو تعثر قصير في الشبكة.
PSRelay retries this by itself. If it keeps happening, restart the PS5's internet connection or use a cable.|PSRelay réessaie tout seul. Si cela continue, relancez la connexion internet de la PS5 ou utilisez un câble.|PSRelay versucht es von selbst erneut. Passiert es weiter, starte die Internetverbindung der PS5 neu oder nimm ein Kabel.|يعيد PSRelay المحاولة وحده. إن تكرر، أعد تشغيل اتصال PS5 بالإنترنت أو استخدم كابلًا.
Remote Play is busy on your PS5|La lecture à distance est occupée sur votre PS5|Remote Play ist auf deiner PS5 belegt|اللعب عن بُعد مشغول على PS5
Another device is already using Remote Play on this PS5.|Un autre appareil utilise déjà la lecture à distance sur cette PS5.|Ein anderes Gerät nutzt Remote Play schon auf dieser PS5.|جهاز آخر يستخدم اللعب عن بُعد على هذا الـ PS5.
Close Remote Play on the other device, then connect again.|Fermez-la sur l'autre appareil, puis reconnectez-vous.|Schließe Remote Play auf dem anderen Gerät und verbinde dich neu.|أغلقه على الجهاز الآخر ثم اتصل مجددًا.
Remote Play crashed on your PS5|La lecture à distance a planté sur votre PS5|Remote Play ist auf deiner PS5 abgestürzt|تعطل اللعب عن بُعد على PS5
The PS5's Remote Play service stopped.|Le service de lecture à distance de la PS5 s'est arrêté.|Der Remote-Play-Dienst der PS5 wurde beendet.|توقفت خدمة اللعب عن بُعد في PS5.
Restart the PS5, then connect again.|Redémarrez la PS5, puis reconnectez-vous.|Starte die PS5 neu und verbinde dich wieder.|أعد تشغيل PS5 ثم اتصل مجددًا.
Your PS5 and PSRelay don't agree on the Remote Play version|Votre PS5 et PSRelay n'ont pas la même version de la lecture à distance|PS5 und PSRelay haben verschiedene Remote-Play-Versionen|إصدار اللعب عن بُعد مختلف بين PS5 وPSRelay
Update the PS5's system software, and PSRelay.|Mettez à jour le logiciel de la PS5 et PSRelay.|Aktualisiere die Systemsoftware der PS5 und PSRelay.|حدّث برنامج نظام PS5 وPSRelay.
The connection to your PS5 dropped|La connexion à votre PS5 a coupé|Die Verbindung zur PS5 brach ab|انقطع الاتصال بـ PS5
Nothing this PC sent reached the PS5 for a while (its packets still arrived here), so the PS5 closed the stream. PSRelay reconnects by itself.|Rien de ce PC n'atteignait plus la PS5 (ses paquets arrivaient encore ici), elle a donc fermé le stream. PSRelay se reconnecte tout seul.|Von diesem PC kam eine Weile nichts bei der PS5 an (ihre Pakete kamen hier an), darum beendete sie den Stream. PSRelay verbindet sich von selbst neu.|لم يصل شيء من هذا الكمبيوتر إلى PS5 لفترة (مع وصول حزمه إلى هنا)، فأغلق البث. يعيد PSRelay الاتصال وحده.
If it keeps happening, it's usually the route between the two networks. A cable on this side helps if you're on Wi-Fi.|Si cela continue, c'est souvent le trajet entre les deux réseaux. Un câble de ce côté aide si vous êtes en Wi-Fi.|Passiert es weiter, liegt es meist am Weg zwischen den Netzen. Ein Kabel hier hilft, wenn du WLAN nutzt.|إن تكرر فالسبب غالبًا الطريق بين الشبكتين. يفيد الكابل هنا إن كنت على Wi-Fi.
Your PS5 ended the stream|Votre PS5 a terminé le stream|Deine PS5 hat den Stream beendet|أنهى PS5 البث
It went into rest mode, was turned off, or Remote Play was stopped on it.|Elle s'est mise en veille, a été éteinte, ou la lecture à distance y a été arrêtée.|Sie ging in den Ruhemodus, wurde ausgeschaltet oder Remote Play wurde dort beendet.|دخل وضع السكون أو أُطفئ أو أُوقف اللعب عن بُعد عليه.
Your PS5 stopped the stream|Votre PS5 a arrêté le stream|Deine PS5 hat den Stream gestoppt|أوقف PS5 البث
The PS5 closed the connection: it may have gone into rest mode or lost its network.|La PS5 a fermé la connexion : elle est peut-être en veille ou a perdu son réseau.|Die PS5 schloss die Verbindung: Vielleicht ging sie in den Ruhemodus oder verlor ihr Netz.|أغلق PS5 الاتصال: ربما دخل وضع السكون أو فقد شبكته.
Check the PS5 is on and connected, then connect again.|Vérifiez que la PS5 est allumée et connectée, puis reconnectez-vous.|Prüfe, ob die PS5 an und verbunden ist, und verbinde dich neu.|تأكد أن PS5 يعمل ومتصل ثم اتصل مجددًا.
Your PS5 refused the connection|Votre PS5 a refusé la connexion|Deine PS5 hat die Verbindung abgelehnt|رفض PS5 الاتصال
It may be busy pairing with another device, or this PC's pairing was removed on the PS5.|Elle s'associe peut-être à un autre appareil, ou l'association de ce PC a été supprimée.|Vielleicht koppelt sie gerade ein anderes Gerät, oder die Kopplung dieses PCs wurde entfernt.|ربما يُقرن جهازًا آخر، أو أُزيل إقران هذا الكمبيوتر منه.
If this keeps happening, pair the PS5 again (press Up on home, then Add a PS5).|Si cela continue, associez à nouveau la PS5 (Haut à l'accueil, puis Ajouter une PS5).|Passiert es weiter, kopple die PS5 neu (Hoch auf der Startseite, dann PS5 hinzufügen).|إن تكرر فأقرن PS5 مجددًا (أعلى في الرئيسية ثم إضافة PS5).
Couldn't reach your PS5|Impossible de joindre votre PS5|Deine PS5 ist nicht erreichbar|تعذر الوصول إلى PS5
The PS5 didn't answer. It may be off, asleep without network wake-up, or a firewall is in the way.|La PS5 n'a pas répondu. Elle est peut-être éteinte, en veille sans réveil par le réseau, ou bloquée par un pare-feu.|Die PS5 antwortete nicht. Sie ist vielleicht aus, schläft ohne Aufwecken übers Netz, oder eine Firewall ist im Weg.|لم يستجب PS5. ربما هو مطفأ أو في السكون دون إيقاظ من الشبكة أو يحجبه جدار حماية.
Check the PS5 is on, or in rest mode with Stay Connected to the Internet turned on.|Vérifiez que la PS5 est allumée, ou en mode repos avec Rester connecté à Internet activé.|Prüfe, ob die PS5 an ist oder im Ruhemodus mit Mit dem Internet verbunden bleiben.|تأكد أن PS5 يعمل، أو في وضع السكون مع تفعيل «ابق على اتصال دائم بالإنترنت».
Your PS5 didn't answer through PSN|Votre PS5 n'a pas répondu via PSN|Deine PS5 hat über PSN nicht geantwortet|لم يستجب PS5 عبر PSN
It isn't connected to the internet (check its cable or Wi-Fi), it's off, or it's in rest mode without Stay Connected to the Internet.|Elle n'est pas connectée à Internet (vérifiez son câble ou Wi-Fi), elle est éteinte, ou en mode repos sans Rester connecté à Internet.|Sie ist nicht mit dem Internet verbunden (Kabel oder WLAN prüfen), aus, oder im Ruhemodus ohne Mit dem Internet verbunden bleiben.|غير متصل بالإنترنت (تحقق من كابله أو Wi-Fi)، أو مطفأ، أو في السكون دون «ابق على اتصال دائم بالإنترنت».
Check the PS5's network cable or Wi-Fi first. Then PS5: Settings → System → Power Saving → Features Available in Rest Mode: turn on Stay Connected to the Internet and Enable Turning On PS5 from Network.|Vérifiez d'abord le câble ou le Wi-Fi de la PS5. Puis sur la PS5 : Paramètres → Système → Gestion de l'alimentation → Fonctionnalités disponibles en mode repos : activez Rester connecté à Internet et Autoriser la mise sous tension de la PS5 depuis le réseau.|Prüfe zuerst Kabel oder WLAN der PS5. Dann an der PS5: Einstellungen → System → Energie sparen → Im Ruhemodus verfügbare Funktionen: Schalte Mit dem Internet verbunden bleiben und Einschalten der PS5 aus dem Netzwerk aktivieren ein.|تحقق أولًا من كابل PS5 أو Wi-Fi. ثم على PS5: الإعدادات ← النظام ← حفظ الطاقة ← الميزات المتوفرة في وضع السكون: شغّل «ابق على اتصال دائم بالإنترنت» و«تمكين تشغيل جهاز PS5 من الشبكة».
PSN couldn't connect you to your PS5|PSN n'a pas pu vous relier à votre PS5|PSN konnte dich nicht mit deiner PS5 verbinden|لم يستطع PSN وصلك بـ PS5
PSN found the PS5, but a router or firewall on one side blocked the connection.|PSN a trouvé la PS5, mais un routeur ou un pare-feu a bloqué la connexion.|PSN fand die PS5, aber ein Router oder eine Firewall blockierte die Verbindung.|وجد PSN جهاز PS5، لكن جهاز توجيه أو جدار حماية منع الاتصال.
Try another network (a phone hotspot often works), or turn on UPnP on the router at home.|Essayez un autre réseau (un partage de connexion marche souvent), ou activez UPnP sur le routeur à la maison.|Versuche ein anderes Netz (oft klappt ein Handy-Hotspot) oder schalte UPnP am Router zu Hause ein.|جرّب شبكة أخرى (نقطة اتصال الهاتف تنجح غالبًا)، أو شغّل UPnP في جهاز التوجيه بالمنزل.
Sony's PSN servers were too slow to answer|Les serveurs PSN de Sony ont mis trop de temps à répondre|Sonys PSN-Server antworteten zu langsam|تأخرت خوادم PSN من Sony في الرد
The connection to your PS5 was being set up through PSN, but Sony's servers didn't reply in time.|La connexion à votre PS5 se préparait via PSN, mais les serveurs de Sony n'ont pas répondu à temps.|Die Verbindung wurde über PSN aufgebaut, aber Sonys Server antworteten nicht rechtzeitig.|كان الاتصال بـ PS5 يُجهَّز عبر PSN، لكن خوادم Sony لم ترد في الوقت.
Try again. If it keeps happening at a certain time of day, it's usually the route to Sony's servers from your internet provider.|Réessayez. Si cela arrive toujours à la même heure, c'est souvent le trajet de votre fournisseur vers les serveurs de Sony.|Versuche es nochmal. Passiert es immer zur gleichen Tageszeit, liegt es meist am Weg deines Anbieters zu Sony.|حاول مجددًا. إن تكرر في وقت معين من اليوم فالسبب غالبًا طريق مزود الإنترنت إلى خوادم Sony.
Couldn't connect to your PS5 through PSN|Connexion à votre PS5 impossible via PSN|Verbindung zur PS5 über PSN nicht möglich|تعذر الاتصال بـ PS5 عبر PSN
PSN didn't complete the connection to your PS5.|PSN n'a pas terminé la connexion à votre PS5.|PSN hat die Verbindung zur PS5 nicht hergestellt.|لم يكمل PSN الاتصال بـ PS5.
Try again. If it keeps failing, save a diagnostics report and share it.|Réessayez. Si cela échoue encore, enregistrez un rapport de diagnostic et partagez-le.|Versuche es nochmal. Klappt es nicht, speichere einen Diagnosebericht und teile ihn.|حاول مجددًا. إن استمر الفشل فاحفظ تقرير تشخيص وشاركه.
This PS5 asks for a login PIN|Cette PS5 demande un code PIN|Diese PS5 verlangt eine PIN|يطلب PS5 هذا رمز PIN للدخول
Your graphics driver doesn't support Vulkan|Votre pilote graphique ne prend pas en charge Vulkan|Dein Grafiktreiber unterstützt Vulkan nicht|تعريف الرسوميات لا يدعم Vulkan
Update the graphics driver.|Mettez à jour le pilote graphique.|Aktualisiere den Grafiktreiber.|حدّث تعريف الرسوميات.
The connection failed while the stream was starting|La connexion a échoué au démarrage du stream|Die Verbindung scheiterte beim Start des Streams|فشل الاتصال أثناء بدء البث
Messages between this PC and your PS5 got lost while the stream was being set up.|Des messages entre ce PC et votre PS5 se sont perdus pendant la préparation du stream.|Nachrichten zwischen diesem PC und deiner PS5 gingen beim Aufbau verloren.|ضاعت رسائل بين هذا الكمبيوتر وPS5 أثناء إعداد البث.
PSRelay retries by itself. If it keeps happening, your internet connection may be losing packets: restart the router, or try a cable or another network.|PSRelay réessaie tout seul. Si cela continue, votre connexion perd peut-être des paquets : redémarrez le routeur, ou essayez un câble ou un autre réseau.|PSRelay versucht es von selbst erneut. Passiert es weiter, verliert dein Internet vielleicht Pakete: Router neu starten, Kabel oder anderes Netz versuchen.|يعيد PSRelay المحاولة وحده. إن تكرر فقد يفقد اتصالك حزمًا: أعد تشغيل جهاز التوجيه أو جرّب كابلًا أو شبكة أخرى.
The connection stopped delivering video|La connexion n'apporte plus de vidéo|Es kam kein Video mehr an|توقف وصول الفيديو
No video arrived for a few seconds. That's usually Wi-Fi interference or a busy network.|Aucune vidéo pendant quelques secondes. C'est souvent des interférences Wi-Fi ou un réseau chargé.|Einige Sekunden kam kein Video an. Meist stört etwas das WLAN oder das Netz ist voll.|لم يصل فيديو لثوانٍ. السبب غالبًا تشويش Wi-Fi أو شبكة مزدحمة.
Use 5 GHz Wi-Fi or a cable, or choose Quality: Balanced (Settings → Picture).|Utilisez le Wi-Fi 5 GHz ou un câble, ou choisissez Qualité : Équilibré (Paramètres → Image).|Nimm 5-GHz-WLAN oder ein Kabel oder wähle Qualität: Ausgewogen (Einstellungen → Bild).|استخدم Wi-Fi بتردد 5 GHz أو كابلًا، أو اختر الجودة: متوازن (الإعدادات ← الصورة).
The PS5 didn't start sending video|La PS5 n'a pas commencé à envoyer la vidéo|Die PS5 hat kein Video gesendet|لم يبدأ PS5 إرسال الفيديو
The connection opened, but no picture followed.|La connexion s'est ouverte, mais aucune image n'a suivi.|Die Verbindung stand, aber es kam kein Bild.|فُتح الاتصال لكن لم تصل صورة.
Check the PS5 is on and not busy with an update, then connect again.|Vérifiez que la PS5 est allumée et ne se met pas à jour, puis reconnectez-vous.|Prüfe, ob die PS5 an ist und nicht gerade aktualisiert, und verbinde dich neu.|تأكد أن PS5 يعمل وليس مشغولًا بتحديث ثم اتصل مجددًا.
The stream window froze|La fenêtre du stream s'est figée|Das Stream-Fenster ist eingefroren|تجمدت نافذة البث
If it happens again, save a diagnostics report and share it.|Si cela se reproduit, enregistrez un rapport de diagnostic et partagez-le.|Passiert es wieder, speichere einen Diagnosebericht und teile ihn.|إن تكرر فاحفظ تقرير تشخيص وشاركه.
The streaming engine crashed|Le moteur de stream a planté|Die Streaming-Engine ist abgestürzt|تعطل محرك البث
Save a diagnostics report (Settings → PSRelay) and share it, so it can be fixed.|Enregistrez un rapport de diagnostic (Paramètres → PSRelay) et partagez-le, pour qu'on le corrige.|Speichere einen Diagnosebericht (Einstellungen → PSRelay) und teile ihn, damit es behoben wird.|احفظ تقرير تشخيص (الإعدادات ← PSRelay) وشاركه ليُصلح.
Save a diagnostics report (Settings → PSRelay) and share it.|Enregistrez un rapport de diagnostic (Paramètres → PSRelay) et partagez-le.|Speichere einen Diagnosebericht (Einstellungen → PSRelay) und teile ihn.|احفظ تقرير تشخيص (الإعدادات ← PSRelay) وشاركه.
The stream couldn't start|Le stream n'a pas pu démarrer|Der Stream konnte nicht starten|تعذر بدء البث
The stream ended with an error|Le stream s'est terminé sur une erreur|Der Stream endete mit einem Fehler|انتهى البث بخطأ
The streaming engine closed normally (for example, the PS5 went into rest mode).|Le moteur de stream s'est fermé normalement (par exemple, la PS5 s'est mise en veille).|Die Streaming-Engine wurde normal beendet (etwa weil die PS5 in den Ruhemodus ging).|أُغلق محرك البث بشكل طبيعي (مثلًا دخل PS5 وضع السكون).
Before that: {}|Avant cela : {}|Davor: {}|قبل ذلك: {}
Set bitrate to 25 Mbps|Mettre le débit à 25 Mbps|Bitrate auf 25 Mbps stellen|ضبط معدل البت على 25 Mbps
Use the Sharp scaler|Utiliser l'échelle Net|Skalierung Scharf nutzen|استخدام التكبير «حاد»
Switch to HEVC|Passer à HEVC|Zu HEVC wechseln|التبديل إلى HEVC
✓ Done: {}, from your next stream|✓ C'est fait : {}, dès votre prochain stream|✓ Erledigt: {}, ab deinem nächsten Stream|✓ تم: {}، من البث القادم
Video was decoded without the graphics chip|La vidéo a été décodée sans la puce graphique|Video wurde ohne den Grafikchip decodiert|فُك ترميز الفيديو دون شريحة الرسوميات
Close other apps that play video, then connect again.|Fermez les autres applications vidéo, puis reconnectez-vous.|Schließe andere Video-Apps und verbinde dich neu.|أغلق تطبيقات الفيديو الأخرى ثم اتصل مجددًا.
Drawing fell behind on this PC|L'affichage a pris du retard sur ce PC|Die Anzeige kam auf diesem PC nicht nach|تأخر رسم الصورة على هذا الكمبيوتر
Set Sharpening & scaling to Sharp.|Réglez Netteté et échelle sur Net.|Stelle Schärfen und Skalieren auf Scharf.|اضبط «التوضيح والتكبير» على «حاد».
This PC was on slow 2.4 GHz Wi-Fi|Ce PC était sur un Wi-Fi 2.4 GHz lent|Dieser PC war im langsamen 2.4-GHz-WLAN|كان هذا الكمبيوتر على Wi-Fi بطيء بتردد 2.4 GHz
Use your router's 5 GHz Wi-Fi, or a cable.|Utilisez le Wi-Fi 5 GHz de votre routeur, ou un câble.|Nimm das 5-GHz-WLAN deines Routers oder ein Kabel.|استخدم Wi-Fi بتردد 5 GHz أو كابلًا.
Packets went missing between here and your PS5's home|Des paquets se sont perdus entre ici et la maison de votre PS5|Pakete gingen zwischen hier und dem Zuhause deiner PS5 verloren|ضاعت حزم بين هنا ومنزل PS5
Try a lower bitrate, or play at a quieter hour.|Essayez un débit plus bas, ou jouez à une heure plus calme.|Versuche eine niedrigere Bitrate oder spiele zu einer ruhigeren Zeit.|جرّب معدل بت أقل أو العب في وقت أهدأ.
Packets went missing on your Wi-Fi|Des paquets se sont perdus sur votre Wi-Fi|Pakete gingen in deinem WLAN verloren|ضاعت حزم على شبكة Wi-Fi لديك
Your Wi-Fi kept pausing in quiet scenes|Votre Wi-Fi s'interrompait dans les scènes calmes|Dein WLAN machte in ruhigen Szenen immer wieder Pausen|ظلّت شبكة Wi-Fi لديك تتوقف في المشاهد الهادئة
Plug this PC in and turn battery saver off, or use a cable.|Branchez ce PC et désactivez l'économiseur de batterie, ou utilisez un câble.|Schließ diesen PC ans Netzteil an und schalte den Energiesparmodus aus, oder nimm ein Kabel.|صِل هذا الكمبيوتر بالكهرباء وأوقف موفّر البطارية، أو استخدم كابلًا.
Sit closer to the router, or use a cable.|Rapprochez-vous du routeur, ou utilisez un câble.|Setz dich näher an den Router oder nimm ein Kabel.|اجلس أقرب إلى جهاز التوجيه أو استخدم كابلًا.
This PC is on a cable, so it was likely the PS5's own Wi-Fi|Ce PC est câblé, c'était donc sans doute le Wi-Fi de la PS5|Dieser PC hängt am Kabel, also lag es wohl am WLAN der PS5|هذا الكمبيوتر موصول بكابل، فالأرجح أنه Wi-Fi الخاص بـ PS5
Connect the PS5 to the router with a cable.|Reliez la PS5 au routeur avec un câble.|Verbinde die PS5 per Kabel mit dem Router.|صِل PS5 بجهاز التوجيه بكابل.
{}. {}|{}. {}|{}. {}|{}. {}
H.264 from the PS5 comes in more slices than the decoder is built for, which can show as artifacts. HEVC (Settings → Picture → More picture settings) avoids that and looks sharper at the same bitrate.|Le H.264 de la PS5 arrive en plus de morceaux que prévu pour le décodeur, ce qui peut créer des défauts. HEVC (Paramètres → Image → Plus de paramètres d'image) l'évite et est plus net au même débit.|H.264 von der PS5 kommt in mehr Teilen, als der Decoder erwartet, das kann Bildfehler geben. HEVC (Einstellungen → Bild → Weitere Bildeinstellungen) vermeidet das und ist bei gleicher Bitrate schärfer.|يصل H.264 من PS5 بأجزاء أكثر مما صُمم له فك الترميز، وقد تظهر عيوب. HEVC (الإعدادات ← الصورة ← المزيد من إعدادات الصورة) يتجنب ذلك وهو أكثر حدة عند معدل البت نفسه.
This PC was on 2.4 GHz Wi-Fi, which is slower and more crowded than 5 GHz. Connect to your router's 5 GHz network (often the same name with 5G), or use a cable.|Ce PC était sur le Wi-Fi 2.4 GHz, plus lent et plus chargé que le 5 GHz. Connectez-vous au réseau 5 GHz de votre routeur (souvent le même nom avec 5G), ou utilisez un câble.|Dieser PC war im 2.4-GHz-WLAN, das langsamer und voller ist als 5 GHz. Verbinde dich mit dem 5-GHz-Netz deines Routers (oft gleicher Name mit 5G) oder nimm ein Kabel.|كان هذا الكمبيوتر على Wi-Fi بتردد 2.4 GHz، وهو أبطأ وأكثر ازدحامًا من 5 GHz. اتصل بشبكة 5 GHz (غالبًا الاسم نفسه مع 5G) أو استخدم كابلًا.
The stream reconnected during play. A steadier connection (cable or 5 GHz) helps most.|Le stream s'est reconnecté en cours de jeu. Une connexion plus stable (câble ou 5 GHz) aide le plus.|Der Stream hat sich beim Spielen neu verbunden. Eine stabilere Verbindung (Kabel oder 5 GHz) hilft am meisten.|أعاد البث الاتصال أثناء اللعب. اتصال أثبت (كابل أو 5 GHz) يفيد أكثر.
The PS5 sent at most about 30 Mbps (bitrate set to 40 Mbps) and packets were lost. Setting the bitrate to about 25 Mbps makes its bursts smaller, so fewer are lost, with no loss of picture.|La PS5 a envoyé au plus environ 30 Mbps (débit réglé à 40 Mbps) et des paquets se sont perdus. Régler le débit vers 25 Mbps réduit ses rafales : moins de pertes, sans perte d'image.|Die PS5 sendete höchstens etwa 30 Mbps (Bitrate auf 40 Mbps) und Pakete gingen verloren. Etwa 25 Mbps machen die Schübe kleiner, also geht weniger verloren, ohne Bildverlust.|أرسل PS5 نحو 30 Mbps كحد أقصى (والإعداد 40 Mbps) وضاعت حزم. ضبط معدل البت على نحو 25 Mbps يصغّر الدفعات فيقل الفقد دون خسارة في الصورة.
Sound ran out a few times a minute (packets lost or late on the network). PSRelay kept a bigger sound cushion after each one; a steadier connection (cable or 5 GHz) helps most.|Le son a manqué quelques fois par minute (paquets perdus ou en retard). PSRelay a gardé plus de réserve à chaque fois ; une connexion plus stable (câble ou 5 GHz) aide le plus.|Der Ton setzte einige Male pro Minute aus (Pakete verloren oder zu spät). PSRelay hielt danach mehr Puffer; eine stabilere Verbindung (Kabel oder 5 GHz) hilft am meisten.|انقطع الصوت بضع مرات في الدقيقة (حزم ضائعة أو متأخرة). زاد PSRelay احتياطي الصوت بعد كل مرة، واتصال أثبت (كابل أو 5 GHz) يفيد أكثر.
Video was decoded in software, not on the graphics chip. Close any other streaming app that may be holding the video decoder; if that isn't it, updating the graphics driver usually helps.|La vidéo a été décodée par logiciel, pas par la puce graphique. Fermez toute autre application de streaming qui occupe le décodeur ; sinon, mettre à jour le pilote graphique aide souvent.|Video wurde per Software decodiert, nicht auf dem Grafikchip. Schließe andere Streaming-Apps, die den Decoder belegen; sonst hilft meist ein neuer Grafiktreiber.|فُك ترميز الفيديو بالبرنامج لا بشريحة الرسوميات. أغلق أي تطبيق بث آخر قد يشغل فك الترميز، وإلا فتحديث تعريف الرسوميات يفيد غالبًا.
Round trip to the PS5 averaged 48 ms. Through PSN that's normal; at home, try a cable.|L'aller-retour vers la PS5 a pris en moyenne 48 ms. Via PSN c'est normal ; à la maison, essayez un câble.|Hin und zurück zur PS5 dauerte es im Schnitt 48 ms. Über PSN ist das normal; zu Hause versuche ein Kabel.|متوسط الرحلة ذهابًا وإيابًا إلى PS5 48 مللي ثانية. هذا طبيعي عبر PSN، وفي المنزل جرّب كابلًا.
Frames were dropped. Try 5 GHz Wi-Fi or a cable, or a lower bitrate.|Des images ont été perdues. Essayez le Wi-Fi 5 GHz ou un câble, ou un débit plus bas.|Bilder gingen verloren. Versuche 5-GHz-WLAN, ein Kabel oder eine niedrigere Bitrate.|سقطت إطارات. جرّب Wi-Fi بتردد 5 GHz أو كابلًا أو معدل بت أقل.
Your PS5 was asked to go into rest mode.|Votre PS5 a reçu la demande de passer en mode repos.|Deine PS5 wurde gebeten, in den Ruhemodus zu gehen.|طُلب من PS5 دخول وضع السكون.
The sleep timer ended your stream.|La minuterie a terminé votre stream.|Der Sleeptimer hat deinen Stream beendet.|أنهى مؤقت النوم البث.
Stream ended|Stream terminé|Stream beendet|انتهى البث
Stream stalled (no data for 4s)|Stream bloqué (aucune donnée depuis 4s)|Stream steht (keine Daten seit 4s)|توقف البث (لا بيانات منذ 4 ث)
Video window stopped responding|La fenêtre vidéo ne répond plus|Das Videofenster reagiert nicht mehr|توقفت نافذة الفيديو عن الاستجابة
No video arrived from the PS5|Aucune vidéo n'est arrivée de la PS5|Von der PS5 kam kein Video an|لم يصل فيديو من PS5
Couldn't start the streaming engine: {}|Impossible de démarrer le moteur de stream : {}|Streaming-Engine startet nicht: {}|تعذر تشغيل محرك البث: {}
The streaming engine stopped unexpectedly (code {})|Le moteur de stream s'est arrêté de façon inattendue (code {})|Die Streaming-Engine wurde unerwartet beendet (Code {})|توقف محرك البث فجأة (الرمز {})
Restoring the picture: your PS5 kept its bitrate low after a network hiccup|Image en cours de rétablissement : votre PS5 a gardé un débit bas après un accroc du réseau|Bild wird wiederhergestellt: Deine PS5 hielt die Bitrate nach einem Aussetzer niedrig|جارٍ استعادة الصورة: أبقى PS5 معدل البت منخفضًا بعد تعثر الشبكة
Reconnecting as you asked|Reconnexion, comme demandé|Wird wie gewünscht neu verbunden|إعادة الاتصال كما طلبت
Starting the streaming engine|Démarrage du moteur de stream|Streaming-Engine startet|تشغيل محرك البث
Loading your settings|Chargement de vos paramètres|Einstellungen werden geladen|تحميل إعداداتك
Checking your network|Vérification de votre réseau|Netz wird geprüft|فحص شبكتك
Waking your PS5|Réveil de votre PS5|PS5 wird geweckt|إيقاظ PS5
Waking your PS5…|Réveil de votre PS5…|PS5 wird geweckt…|جارٍ إيقاظ PS5…
Waking your PS5… 6 s|Réveil de votre PS5… 6 s|PS5 wird geweckt… 6 s|جارٍ إيقاظ PS5… 6 ث
Connecting to PS5|Connexion à la PS5|Verbinde mit der PS5|الاتصال بـ PS5
Signing in to PSN|Connexion à PSN|Anmeldung bei PSN|تسجيل الدخول إلى PSN
Already on|Déjà allumée|Schon an|يعمل بالفعل
Finding your PS5 through PSN. This takes a few seconds longer than at home.|Recherche de votre PS5 via PSN. Cela prend quelques secondes de plus qu'à la maison.|Deine PS5 wird über PSN gesucht. Das dauert etwas länger als zu Hause.|البحث عن PS5 عبر PSN. يستغرق ثوانيَ أكثر من المنزل.
Streaming through PSN|Stream via PSN|Stream über PSN|البث عبر PSN
Streaming on your home network|Stream sur votre réseau|Stream im Heimnetz|البث على شبكتك المنزلية
Your PS5 didn't wake within 30 s. Trying to connect anyway.|Votre PS5 ne s'est pas réveillée en 30 s. On essaie quand même.|Deine PS5 wachte nicht in 30 s auf. Es wird trotzdem versucht.|لم يستيقظ PS5 خلال 30 ث. نحاول الاتصال على أي حال.
Your PS5 is in rest mode and PSRelay couldn't wake it. Press the PS button on a controller paired to it.|Votre PS5 est en mode repos et PSRelay n'a pas pu la réveiller. Appuyez sur la touche PS d'une manette associée.|Deine PS5 ist im Ruhemodus und PSRelay konnte sie nicht wecken. Drücke die PS-Taste an einem gekoppelten Controller.|PS5 في وضع السكون ولم يستطع PSRelay إيقاظه. اضغط زر PS على وحدة تحكم مقرنة به.
Sign in to PSN (press Up on home, then PlayStation account) to connect from outside your home network.|Connectez-vous à PSN (Haut à l'accueil, puis Compte PlayStation) pour jouer hors de votre réseau.|Melde dich bei PSN an (Hoch auf der Startseite, dann PlayStation-Konto), um von außerhalb zu verbinden.|سجّل الدخول إلى PSN (أعلى في الرئيسية ثم حساب PlayStation) للاتصال من خارج شبكتك.
To play through PSN, sign in to PSN once more: press Up on home, then PlayStation account. Sign-ins from before v1.13 are missing the PC ID that PSN connections need.|Pour jouer via PSN, reconnectez-vous à PSN : Haut à l'accueil, puis Compte PlayStation. Les connexions d'avant la v1.13 n'ont pas l'identifiant de PC nécessaire.|Um über PSN zu spielen, melde dich nochmal an: Hoch auf der Startseite, dann PlayStation-Konto. Anmeldungen vor v1.13 fehlt die nötige PC-ID.|للعب عبر PSN سجّل الدخول مرة أخرى: أعلى في الرئيسية ثم حساب PlayStation. تسجيلات ما قبل الإصدار 1.13 ينقصها معرّف الكمبيوتر المطلوب.
Something went wrong while connecting ({}). Try again; if it keeps happening, a diagnostics report (Settings → PSRelay) shows why.|Un problème est survenu pendant la connexion ({}). Réessayez ; si cela continue, un rapport de diagnostic (Paramètres → PSRelay) montre pourquoi.|Beim Verbinden ging etwas schief ({}). Versuche es nochmal; sonst zeigt ein Diagnosebericht (Einstellungen → PSRelay), warum.|حدث خطأ أثناء الاتصال ({}). حاول مجددًا، وإن تكرر فتقرير التشخيص (الإعدادات ← PSRelay) يبيّن السبب.
PSRelay's streaming engine is missing from this copy. Download PSRelay again from the releases page.|Le moteur de stream manque dans cette copie. Téléchargez à nouveau PSRelay.|In dieser Kopie fehlt die Streaming-Engine. Lade PSRelay neu herunter.|محرك البث مفقود من هذه النسخة. نزّل PSRelay مجددًا.
Your internet connection is losing packets (12% lost on the way to the internet, not just to your PS5), so reconnecting now would likely fail. Checking again in 5s|Votre connexion internet perd des paquets (12% perdus vers Internet, pas seulement vers votre PS5), se reconnecter maintenant échouerait sans doute. Nouvelle vérification dans 5s|Dein Internet verliert Pakete (12% auf dem Weg ins Internet, nicht nur zur PS5), Wiederverbinden würde jetzt wohl scheitern. Neue Prüfung in 5s|اتصالك بالإنترنت يفقد حزمًا (12% في الطريق إلى الإنترنت لا إلى PS5 فقط)، فإعادة الاتصال الآن ستفشل غالبًا. نتحقق مجددًا خلال 5 ث
A stream is already running.|Un stream est déjà en cours.|Es läuft schon ein Stream.|يوجد بث يعمل بالفعل.
Pick a PS5 first.|Choisissez d'abord une PS5.|Wähle zuerst eine PS5.|اختر PS5 أولًا.
Sign in to PSN first.|Connectez-vous d'abord à PSN.|Melde dich zuerst bei PSN an.|سجّل الدخول إلى PSN أولًا.
That PS5's PSN details are missing. Search again.|Les infos PSN de cette PS5 manquent. Relancez la recherche.|Die PSN-Daten dieser PS5 fehlen. Suche erneut.|تفاصيل PSN لهذا الـ PS5 مفقودة. ابحث مجددًا.
Type a name first.|Saisissez d'abord un nom.|Gib zuerst einen Namen ein.|اكتب اسمًا أولًا.
That PS5 isn't in the list any more.|Cette PS5 n'est plus dans la liste.|Diese PS5 ist nicht mehr in der Liste.|لم يعد هذا الجهاز في القائمة.
Another PS5 already has that name.|Une autre PS5 porte déjà ce nom.|Eine andere PS5 heißt schon so.|يوجد PS5 آخر بهذا الاسم.
Finish your stream first, then pair.|Terminez d'abord votre stream, puis associez.|Beende zuerst den Stream, dann kopple.|أنهِ البث أولًا ثم أقرن.
Finish your stream first, then update.|Terminez d'abord votre stream, puis mettez à jour.|Beende zuerst den Stream, dann aktualisiere.|أنهِ البث أولًا ثم حدّث.
Finish your stream first, then sign in.|Terminez d'abord votre stream, puis connectez-vous.|Beende zuerst den Stream, dann melde dich an.|أنهِ البث أولًا ثم سجّل الدخول.
That button can't be changed.|Ce bouton ne peut pas changer.|Diese Taste lässt sich nicht ändern.|لا يمكن تغيير هذا الزر.
This controller has no such button.|Cette manette n'a pas ce bouton.|Dieser Controller hat die Taste nicht.|لا يوجد هذا الزر في وحدة التحكم.
The last update didn't install, so PSRelay kept v2.39. Details: {}|La dernière mise à jour ne s'est pas installée, PSRelay reste en v2.39. Détails : {}|Das letzte Update wurde nicht installiert, PSRelay bleibt bei v2.39. Details: {}|لم يُثبَّت آخر تحديث، فبقي PSRelay على 2.39. التفاصيل: {}
No update to install. Check for updates first.|Aucune mise à jour à installer. Vérifiez d'abord.|Kein Update vorhanden. Suche zuerst danach.|لا تحديث للتثبيت. ابحث عن التحديثات أولًا.
Update failed: {}|Échec de la mise à jour : {}|Update fehlgeschlagen: {}|فشل التحديث: {}
Couldn't write the report: {}|Impossible d'écrire le rapport : {}|Bericht nicht gespeichert: {}|تعذرت كتابة التقرير: {}
Couldn't save the mapping: {}|Impossible d'enregistrer les boutons : {}|Belegung nicht gespeichert: {}|تعذر حفظ التخصيص: {}
Couldn't open the sign-in window: {}|Impossible d'ouvrir la fenêtre de connexion : {}|Anmeldefenster öffnet sich nicht: {}|تعذر فتح نافذة الدخول: {}
Couldn't switch full screen: {}|Impossible de changer le plein écran : {}|Vollbild ließ sich nicht umschalten: {}|تعذر تبديل ملء الشاشة: {}
Couldn't reach Sony's servers after 3 tries ({}). Check your internet connection. If it works, the route to Sony may be blocked or very slow: a diagnostics report (Settings → PSRelay) shows which.|Serveurs de Sony injoignables après 3 essais ({}). Vérifiez votre connexion internet. Si elle marche, le trajet vers Sony est peut-être bloqué ou très lent : un rapport de diagnostic (Paramètres → PSRelay) le montre.|Sonys Server nach 3 Versuchen nicht erreicht ({}). Prüfe dein Internet. Geht es, ist der Weg zu Sony blockiert oder sehr langsam: Ein Diagnosebericht (Einstellungen → PSRelay) zeigt es.|تعذر الوصول إلى خوادم Sony بعد 3 محاولات ({}). تحقق من الإنترنت. إن كان يعمل فقد يكون الطريق إلى Sony محجوبًا أو بطيئًا جدًا: يبيّنه تقرير التشخيص (الإعدادات ← PSRelay).
Sony didn't complete the sign-in ({}).|Sony n'a pas terminé la connexion ({}).|Sony hat die Anmeldung nicht abgeschlossen ({}).|لم تكمل Sony تسجيل الدخول ({}).
Sony didn't return a sign-in token. Try again.|Sony n'a pas renvoyé de jeton. Réessayez.|Sony schickte kein Anmeldetoken. Versuche es nochmal.|لم ترسل Sony رمز الدخول. حاول مجددًا.
Sony didn't return your account number. Try again.|Sony n'a pas renvoyé votre numéro de compte. Réessayez.|Sony schickte deine Kontonummer nicht. Versuche es nochmal.|لم ترسل Sony رقم حسابك. حاول مجددًا.
Your PSN sign-in has expired. Sign in again: press Up on home, then PlayStation account.|Votre connexion PSN a expiré. Reconnectez-vous : Haut à l'accueil, puis Compte PlayStation.|Deine PSN-Anmeldung ist abgelaufen. Melde dich neu an: Hoch auf der Startseite, dann PlayStation-Konto.|انتهت صلاحية دخول PSN. سجّل مجددًا: أعلى في الرئيسية ثم حساب PlayStation.
You signed out of PSN.|Vous vous êtes déconnecté de PSN.|Du hast dich von PSN abgemeldet.|سجلت الخروج من PSN.
Sony answered with an error ({}). Try again; if it keeps happening, sign in again: press Up on home, then PlayStation account.|Sony a répondu par une erreur ({}). Réessayez ; si cela continue, reconnectez-vous : Haut à l'accueil, puis Compte PlayStation.|Sony meldete einen Fehler ({}). Versuche es nochmal; sonst melde dich neu an: Hoch auf der Startseite, dann PlayStation-Konto.|ردت Sony بخطأ ({}). حاول مجددًا، وإن تكرر فسجّل الدخول ثانية: أعلى في الرئيسية ثم حساب PlayStation.
Sony's servers are busy or down right now ({}). Try again in a few minutes.|Les serveurs de Sony sont occupés ou en panne ({}). Réessayez dans quelques minutes.|Sonys Server sind überlastet oder gestört ({}). Versuche es in ein paar Minuten.|خوادم Sony مشغولة أو متوقفة الآن ({}). حاول بعد دقائق.
Sony refused the sign-in ({}). Try signing in again.|Sony a refusé la connexion ({}). Reconnectez-vous.|Sony lehnte die Anmeldung ab ({}). Melde dich nochmal an.|رفضت Sony تسجيل الدخول ({}). حاول الدخول مجددًا.
Pairing failed, most likely a wrong or expired code. Get a new code on the PS5 (Link Device) and try again.|L'association a échoué, sans doute un code faux ou expiré. Prenez un nouveau code sur la PS5 (Associer le périphérique) et réessayez.|Koppeln fehlgeschlagen, wohl ein falscher oder abgelaufener Code. Hole an der PS5 einen neuen (Gerät koppeln) und versuche es nochmal.|فشل الإقران، والأرجح أن الرمز خاطئ أو منتهٍ. خذ رمزًا جديدًا من PS5 (إقران الجهاز) وحاول مجددًا.
The PS5 didn't accept your PSN account. Sign out of PSN in PSRelay, sign in again, then retry.|La PS5 n'a pas accepté votre compte PSN. Déconnectez-vous de PSN dans PSRelay, reconnectez-vous, puis réessayez.|Die PS5 nahm dein PSN-Konto nicht an. Melde dich in PSRelay ab und wieder an und versuche es nochmal.|لم يقبل PS5 حساب PSN. سجّل الخروج من PSN في PSRelay ثم الدخول وحاول مجددًا.
Remote Play is already in use on this PS5. Close the other Remote Play session, then try again.|La lecture à distance est déjà utilisée sur cette PS5. Fermez l'autre session, puis réessayez.|Remote Play wird auf dieser PS5 schon genutzt. Schließe die andere Sitzung und versuche es nochmal.|اللعب عن بُعد مستخدم على هذا الجهاز. أغلق الجلسة الأخرى وحاول مجددًا.
Remote Play crashed on the PS5. Restart it, then try again.|La lecture à distance a planté sur la PS5. Redémarrez la PS5, puis réessayez.|Remote Play ist auf der PS5 abgestürzt. Starte die PS5 neu und versuche es nochmal.|تعطل اللعب عن بُعد على PS5. أعد تشغيل PS5 وحاول مجددًا.
This PS5's Remote Play version isn't supported. Update its system software.|La version de lecture à distance de cette PS5 n'est pas prise en charge. Mettez à jour la PS5.|Die Remote-Play-Version dieser PS5 wird nicht unterstützt. Aktualisiere die PS5.|إصدار اللعب عن بُعد على هذا الـ PS5 غير مدعوم. حدّث برنامج النظام.
The PS5 refused the pairing{}. Check the code on the PS5 is still showing and try again.|La PS5 a refusé l'association{}. Vérifiez que le code est toujours affiché et réessayez.|Die PS5 lehnte das Koppeln ab{}. Prüfe, ob der Code noch angezeigt wird, und versuche es nochmal.|رفض PS5 الإقران{}. تأكد أن الرمز ما زال ظاهرًا وحاول مجددًا.
The PS5 refused the pairing. Check the code on the PS5 is still showing and try again.|La PS5 a refusé l'association. Vérifiez que le code est toujours affiché et réessayez.|Die PS5 lehnte das Koppeln ab. Prüfe, ob der Code noch angezeigt wird, und versuche es nochmal.|رفض PS5 الإقران. تأكد أن الرمز ما زال ظاهرًا وحاول مجددًا.
The PS5 answered, but its reply was incomplete. Try pairing again.|La PS5 a répondu, mais la réponse était incomplète. Réessayez l'association.|Die Antwort der PS5 war unvollständig. Kopple nochmal.|رد PS5 لكن الرد غير مكتمل. أقرن مجددًا.
The PS5's reply was empty. Try again.|La réponse de la PS5 était vide. Réessayez.|Die Antwort der PS5 war leer. Versuche es nochmal.|كان رد PS5 فارغًا. حاول مجددًا.
The PS5 closed the connection during pairing. Try again.|La PS5 a fermé la connexion pendant l'association. Réessayez.|Die PS5 schloss die Verbindung beim Koppeln. Versuche es nochmal.|أغلق PS5 الاتصال أثناء الإقران. حاول مجددًا.
The PS5 sent an unexpected reply. Try again.|La PS5 a envoyé une réponse inattendue. Réessayez.|Die PS5 antwortete unerwartet. Versuche es nochmal.|أرسل PS5 ردًا غير متوقع. حاول مجددًا.
The PS5 stopped answering during pairing. Try again.|La PS5 a cessé de répondre pendant l'association. Réessayez.|Die PS5 antwortete beim Koppeln nicht mehr. Versuche es nochmal.|توقف PS5 عن الرد أثناء الإقران. حاول مجددًا.
Your PSN account ID is invalid. Sign in to PSN again.|Votre identifiant PSN n'est pas valide. Reconnectez-vous à PSN.|Deine PSN-Konto-ID ist ungültig. Melde dich neu bei PSN an.|معرّف حساب PSN غير صالح. سجّل الدخول إلى PSN مجددًا.
The PSN account ID must be 8 bytes. Sign in to PSN again.|L'identifiant PSN doit faire 8 octets. Reconnectez-vous à PSN.|Die PSN-Konto-ID muss 8 Byte haben. Melde dich neu bei PSN an.|يجب أن يكون معرّف PSN من 8 بايت. سجّل الدخول إلى PSN مجددًا.
Couldn't connect to the PS5 to pair. Check it's on the same network.|Connexion à la PS5 impossible pour l'association. Vérifiez qu'elle est sur le même réseau.|Keine Verbindung zur PS5 zum Koppeln. Prüfe, ob sie im selben Netz ist.|تعذر الاتصال بـ PS5 للإقران. تأكد أنه على الشبكة نفسها.
The PS5 didn't answer. Keep its Link Device screen (with the code) open, then try again.|La PS5 n'a pas répondu. Gardez son écran Associer le périphérique (avec le code) ouvert, puis réessayez.|Die PS5 antwortete nicht. Lass ihren Bildschirm Gerät koppeln (mit dem Code) offen und versuche es nochmal.|لم يستجب PS5. أبقِ شاشة إقران الجهاز (مع الرمز) مفتوحة ثم حاول مجددًا.
The PS5 refused the pairing search. Keep its Link Device screen (with the code) open while pairing.|La PS5 a refusé la recherche. Gardez son écran Associer le périphérique (avec le code) ouvert pendant l'association.|Die PS5 lehnte die Suche ab. Lass beim Koppeln ihren Bildschirm Gerät koppeln (mit dem Code) offen.|رفض PS5 البحث. أبقِ شاشة إقران الجهاز (مع الرمز) مفتوحة أثناء الإقران.
The download was incomplete. Try again: it carries on from where it stopped.|Le téléchargement était incomplet. Réessayez : il reprend où il s'est arrêté.|Der Download war unvollständig. Versuche es nochmal: Er geht dort weiter, wo er aufgehört hat.|التنزيل غير مكتمل. حاول مجددًا: يُكمل من حيث توقف.
This release has no checksum, so PSRelay won't install it. Try again later.|Cette version n'a pas de somme de contrôle, PSRelay ne l'installe pas. Réessayez plus tard.|Dieser Version fehlt die Prüfsumme, darum installiert PSRelay sie nicht. Versuche es später.|لا يوجد مجموع تحقق لهذا الإصدار، فلن يثبّته PSRelay. حاول لاحقًا.
The download didn't match its checksum, so it wasn't installed.|Le téléchargement ne correspond pas à sa somme de contrôle, il n'a pas été installé.|Der Download passt nicht zur Prüfsumme und wurde nicht installiert.|لا يطابق التنزيل مجموع التحقق، فلم يُثبَّت.
PSRelay can't write to {}. Move the PSRelay folder somewhere you own (e.g. Documents) and try again.|PSRelay ne peut pas écrire dans {}. Déplacez le dossier PSRelay dans un endroit à vous (par ex. Documents) et réessayez.|PSRelay kann nicht in {} schreiben. Verschiebe den PSRelay-Ordner an einen eigenen Ort (z. B. Dokumente) und versuche es nochmal.|لا يستطيع PSRelay الكتابة في {}. انقل مجلد PSRelay إلى مكان تملكه (مثل المستندات) وحاول مجددًا.
Couldn't reach GitHub ({}). Check your internet connection.|GitHub est injoignable ({}). Vérifiez votre connexion internet.|GitHub nicht erreichbar ({}). Prüfe dein Internet.|تعذر الوصول إلى GitHub ({}). تحقق من الإنترنت.
GitHub's answer couldn't be read. Check your internet connection and try again.|La réponse de GitHub est illisible. Vérifiez votre connexion et réessayez.|GitHubs Antwort war nicht lesbar. Prüfe dein Internet und versuche es nochmal.|تعذرت قراءة رد GitHub. تحقق من الإنترنت وحاول مجددًا.
That doesn't look like an IP address or hostname.|Cela ne ressemble pas à une adresse IP ou un nom d'hôte.|Das sieht nicht nach einer IP-Adresse oder einem Hostnamen aus.|لا يبدو هذا عنوان IP أو اسم مضيف.
Enter your PS5's IP address.|Saisissez l'adresse IP de votre PS5.|Gib die IP-Adresse deiner PS5 ein.|أدخل عنوان IP لـ PS5.
Enter the 8-digit PIN shown on your PS5.|Saisissez le code à 8 chiffres affiché sur votre PS5.|Gib den 8-stelligen Code deiner PS5 ein.|أدخل الرمز من 8 أرقام الظاهر على PS5.
The PIN has 8 digits; you entered 6.|Le code a 8 chiffres ; vous en avez saisi 6.|Der Code hat 8 Ziffern; du hast 6 eingegeben.|الرمز من 8 أرقام، وأدخلت 6.
An IP address has four numbers, like 192.168.1.20.|Une adresse IP a quatre nombres, comme 192.168.1.20.|Eine IP-Adresse hat vier Zahlen, wie 192.168.1.20.|عنوان IP من أربعة أرقام، مثل 192.168.1.20.
Each part of an IP address must be 0 to 255.|Chaque partie d'une adresse IP va de 0 à 255.|Jeder Teil einer IP-Adresse liegt zwischen 0 und 255.|كل جزء من عنوان IP بين 0 و255.
That address can't belong to a PS5.|Cette adresse ne peut pas être celle d'une PS5.|Diese Adresse kann keiner PS5 gehören.|لا يمكن أن يكون هذا عنوان PS5.
That IP address has a typo in it.|Cette adresse IP contient une faute.|In dieser IP-Adresse ist ein Tippfehler.|يوجد خطأ كتابة في عنوان IP هذا.
Your network's default is fine.|Le paramètre de votre réseau convient.|Die Vorgabe deines Netzes passt.|إعداد شبكتك الأصلي مناسب.
A 2-core CPU struggles with 1080p; 720p is smoother.|Un processeur à 2 cœurs peine en 1080p ; 720p est plus fluide.|Ein 2-Kern-Prozessor tut sich mit 1080p schwer; 720p ist flüssiger.|معالج بـ 2 من الأنوية يتعب مع 1080p، و720p أسلس.
VPNs add headers; 1400 avoids fragmented packets.|Les VPN alourdissent les paquets ; 1400 évite de les fragmenter.|VPNs vergrößern Pakete; 1400 verhindert zerteilte.|تضيف شبكات VPN بيانات للحزم، و1400 يمنع تجزئتها.
Your GPU decodes HEVC in hardware: sharper picture at the same bitrate.|Votre puce graphique décode HEVC : image plus nette au même débit.|Dein Grafikchip decodiert HEVC: schärferes Bild bei gleicher Bitrate.|شريحة الرسوميات تفك HEVC: صورة أكثر حدة عند معدل البت نفسه.
Your GPU can't decode HEVC in hardware, so H.264 avoids slow software decoding.|Votre puce graphique ne décode pas HEVC, H.264 évite un décodage lent.|Dein Grafikchip kann HEVC nicht decodieren, H.264 vermeidet langsames Software-Decodieren.|لا تفك شريحة الرسوميات HEVC، وH.264 يتجنب الفك البطيء بالبرنامج.
PSRelay doesn't recognise your GPU, so H.264 is the safe choice. Try HEVC if it looks fine.|PSRelay ne reconnaît pas votre puce graphique, H.264 est le choix sûr. Essayez HEVC si tout va bien.|PSRelay kennt deinen Grafikchip nicht, H.264 ist die sichere Wahl. Versuche HEVC, wenn alles gut aussieht.|لا يعرف PSRelay شريحة الرسوميات لديك، فالخيار الآمن H.264. جرّب HEVC إن بدا كل شيء جيدًا.
Couldn't read your GPU; most PCs from 2016 on decode HEVC.|Puce graphique illisible ; la plupart des PC depuis 2016 décodent HEVC.|Grafikchip nicht lesbar; die meisten PCs ab 2016 decodieren HEVC.|تعذرت قراءة شريحة الرسوميات، ومعظم الأجهزة منذ 2016 تفك HEVC.
The PS5 didn't answer pings. Make sure it's on and on the same network (or that ping is allowed).|La PS5 n'a pas répondu aux pings. Vérifiez qu'elle est allumée et sur le même réseau.|Die PS5 antwortete nicht auf Pings. Prüfe, ob sie an und im selben Netz ist.|لم يرد PS5 على الاختبارات. تأكد أنه يعمل وعلى الشبكة نفسها.
Lowered because 5% of test packets were lost.|Baissé car 5% des paquets de test se sont perdus.|Gesenkt, weil 5% der Testpakete verloren gingen.|خُفض لأن 5% من حزم الاختبار ضاعت.
Ping is high (80 ms); 720p recovers faster from hiccups.|Le ping est élevé (80 ms) ; 720p se remet plus vite des accrocs.|Der Ping ist hoch (80 ms); 720p erholt sich schneller.|زمن الاستجابة مرتفع (80 مللي ثانية)، و720p يتعافى أسرع.
Lowered a little for unsteady latency (±12 ms).|Baissé un peu à cause d'une latence irrégulière (±12 ms).|Etwas gesenkt wegen schwankender Latenz (±12 ms).|خُفض قليلًا بسبب تأخير غير ثابت (±12 مللي ثانية).
Gigabit Ethernet has plenty of headroom.|L'Ethernet gigabit a largement de la marge.|Gigabit-Ethernet hat reichlich Reserven.|شبكة Gigabit Ethernet فيها متسع كبير.
Wired connection.|Connexion par câble.|Verbindung per Kabel.|اتصال سلكي.
Switch this PC to your router's 5 GHz network if you can. It's the biggest single improvement.|Passez ce PC sur le réseau 5 GHz de votre routeur si possible. C'est la plus grande amélioration.|Wechsle mit diesem PC ins 5-GHz-Netz, wenn es geht. Das bringt am meisten.|حوّل هذا الكمبيوتر إلى شبكة 5 GHz إن أمكن. هذا أكبر تحسين.
Traffic goes through a VPN, which adds overhead.|Le trafic passe par un VPN, ce qui l'alourdit.|Der Verkehr läuft über ein VPN, das bremst.|تمر البيانات عبر VPN مما يزيد العبء.
Streaming through a VPN adds latency. Turn it off for home streaming if you can.|Un VPN ajoute de la latence. Désactivez-le pour jouer à la maison si possible.|Ein VPN bringt Verzögerung. Schalte es zu Hause aus, wenn es geht.|البث عبر VPN يضيف تأخيرًا. أوقفه للبث المنزلي إن أمكن.
Couldn't identify the connection, so this is a middle setting.|Connexion non reconnue, voici un paramètre moyen.|Verbindung nicht erkannt, daher ein mittlerer Wert.|تعذر تحديد الاتصال، فهذا إعداد متوسط.
Wi-Fi with a modest link|Wi-Fi avec une liaison modeste|WLAN mit mäßiger Verbindung|Wi-Fi باتصال متواضع
Strong {} Wi-Fi ({} Mbps link, {}% signal).|Wi-Fi {} solide (liaison {} Mbps, signal {} %).|Starkes WLAN {} ({} Mbps, Signal {} %).|Wi-Fi {} قوي (اتصال {} Mbps، إشارة {}%).
Menu|Menu|Menü|القائمة
very weak|très faible|sehr schwach|ضعيف جدًا
Used only to pair PS5s on your network (a separately installed chiaki-ng).|Sert seulement à associer les PS5 de votre réseau (un chiaki-ng installé à part).|Nur zum Koppeln im Heimnetz (ein eigens installiertes chiaki-ng).|لإقران أجهزة PS5 على شبكتك فقط (نسخة chiaki-ng مثبتة على حدة).
Pairing a PS5 on your network needs PSRelay's built-in chiaki-ng, which is missing. Re-extract the PSRelay zip, or choose a chiaki.exe folder here.|Associer une PS5 demande le chiaki-ng intégré à PSRelay, qui manque. Extrayez à nouveau le zip, ou choisissez ici un dossier avec chiaki.exe.|Zum Koppeln braucht PSRelay sein eingebautes chiaki-ng, das fehlt. Entpacke die ZIP erneut oder wähle hier einen Ordner mit chiaki.exe.|يحتاج الإقران إلى chiaki-ng المدمج في PSRelay وهو مفقود. استخرج ملف zip مجددًا أو اختر هنا مجلدًا فيه chiaki.exe.
The pairing helper (chiaki-ng) is missing, so new PS5s can't be paired at home. Re-extract PSRelay.|L'outil d'association (chiaki-ng) manque, impossible d'associer de nouvelles PS5. Extrayez à nouveau PSRelay.|Die Kopplungshilfe (chiaki-ng) fehlt, neue PS5s lassen sich nicht koppeln. Entpacke PSRelay erneut.|أداة الإقران (chiaki-ng) مفقودة، فلا يمكن إقران أجهزة PS5 جديدة. استخرج PSRelay مجددًا.
It also asks for your PSN account: sign in with its button, or sign in to PSN in PSRelay first (Your PS5s, PlayStation account) and it's filled in for you.|Il demande aussi votre compte PSN : connectez-vous avec son bouton, ou d'abord à PSN dans PSRelay (Vos PS5, Compte PlayStation) et il sera rempli pour vous.|Es fragt auch nach deinem PSN-Konto: Melde dich mit seiner Taste an oder zuerst in PSRelay bei PSN (Deine PS5s, PlayStation-Konto), dann ist es ausgefüllt.|يطلب أيضًا حساب PSN: سجّل الدخول بزره، أو سجّل أولًا في PSRelay (أجهزة PS5 لديك، حساب PlayStation) فيُملأ لك.
The streaming engine is missing. Re-extract PSRelay.|Le moteur de stream manque. Extrayez à nouveau PSRelay.|Die Streaming-Engine fehlt. Entpacke PSRelay erneut.|محرك البث مفقود. استخرج PSRelay مجددًا.
Paired, but couldn't save it for the streaming engine: {}|Associée, mais impossible de l'enregistrer pour le stream : {}|Gekoppelt, aber nicht für den Stream gespeichert: {}|تم الإقران لكن تعذر حفظه للبث: {}
Picture quality dropped after a network hiccup: your PS5 is sending less than before. Open the Control Center and choose Reconnect to restore it.|La qualité a baissé après un accroc du réseau : votre PS5 envoie moins qu'avant. Ouvrez le Control Center et choisissez Reconnect.|Die Bildqualität sank nach einem Aussetzer: Deine PS5 sendet weniger. Öffne das Control Center und wähle Reconnect.|انخفضت الجودة بعد تعثر الشبكة: يرسل PS5 أقل من قبل. افتح Control Center واختر Reconnect.
PSRelay tried to reconnect {}|PSRelay a essayé de se reconnecter {}|PSRelay versuchte neu zu verbinden {}|حاول PSRelay إعادة الاتصال {}
The update archive doesn't contain PSRelay.exe.|L'archive de mise à jour ne contient pas PSRelay.exe.|Im Update-Archiv fehlt PSRelay.exe.|لا يحتوي ملف التحديث على PSRelay.exe.
This release's list of parts is incomplete, so PSRelay won't install it. Try again later.|La liste des fichiers de cette version est incomplète, PSRelay ne l'installe pas. Réessayez plus tard.|Die Dateiliste dieser Version ist unvollständig, darum installiert PSRelay sie nicht. Versuche es später.|قائمة ملفات هذا الإصدار غير مكتملة، فلن يثبّته PSRelay. حاول لاحقًا.
The update archive contains unsafe paths, so it wasn't installed.|L'archive contient des chemins dangereux, elle n'a pas été installée.|Das Archiv enthält unsichere Pfade und wurde nicht installiert.|يحتوي الملف على مسارات غير آمنة، فلم يُثبَّت.
MTU must be between 576 and 1500.|Le MTU doit être entre 576 et 1500.|Die MTU muss zwischen 576 und 1500 liegen.|يجب أن تكون قيمة MTU بين 576 و1500.
Couldn't change the MTU: {}|Impossible de changer le MTU : {}|MTU ließ sich nicht ändern: {}|تعذر تغيير MTU: {}
MTU change was cancelled, so the system default is in use.|Changement du MTU annulé, la valeur du système est utilisée.|MTU-Änderung abgebrochen, es gilt der Systemwert.|أُلغي تغيير MTU، وتُستخدم قيمة النظام.
bottom button|bouton du bas|untere Taste|الزر السفلي
right button|bouton de droite|rechte Taste|الزر الأيمن
left button|bouton de gauche|linke Taste|الزر الأيسر
top button|bouton du haut|obere Taste|الزر العلوي
What's removed first, on this PC|Ce qui est retiré d'abord, sur ce PC|Was vorher entfernt wird, auf diesem PC|ما يُزال أولًا، على هذا الكمبيوتر
What's removed first, on this TV|Ce qui est retiré d'abord, sur cette TV|Was vorher entfernt wird, auf diesem TV|ما يُزال أولًا، على هذا التلفاز
PS5 names, this PC's name and your Windows user name|Noms des PS5, nom de ce PC et votre nom d'utilisateur Windows|PS5-Namen, Name dieses PCs und dein Windows-Benutzername|أسماء أجهزة PS5 واسم هذا الكمبيوتر واسم مستخدم Windows
PS5 names, this TV's name|Noms des PS5 et de cette TV|PS5-Namen und Name dieses TVs|أسماء أجهزة PS5 واسم هذا التلفاز
Your PSRelay settings, which ones you changed and the menu buttons you pressed|Vos paramètres PSRelay, ceux que vous avez changés et les boutons de menu utilisés|Deine PSRelay-Einstellungen, was du geändert hast und welche Menütasten du gedrückt hast|إعدادات PSRelay لديك وما غيرته منها وأزرار القوائم التي ضغطتها
Your PSRelay settings, which ones you changed and the menu buttons you pressed, plus the first press of each controller button in a stream|Vos paramètres PSRelay, ceux que vous avez changés, les boutons de menu utilisés et le premier appui sur chaque bouton de la manette dans un stream|Deine PSRelay-Einstellungen, was du geändert hast, gedrückte Menütasten und der erste Druck jeder Controller-Taste im Stream|إعدادات PSRelay لديك وما غيرته منها وأزرار القوائم التي ضغطتها وأول ضغطة على كل زر في وحدة التحكم أثناء البث
Sony's sign-in page opens in a new window. Type your email and password there. Your password goes only to Sony, never to PSRelay. You only need to do this once.|La page de connexion de Sony s'ouvre dans une nouvelle fenêtre. Tapez-y votre e-mail et votre mot de passe. Il ne va qu'à Sony, jamais à PSRelay. Une seule fois suffit.|Sonys Anmeldeseite öffnet sich in einem neuen Fenster. Gib dort E-Mail und Passwort ein. Dein Passwort geht nur an Sony, nie an PSRelay. Das ist nur einmal nötig.|تفتح صفحة تسجيل الدخول من Sony في نافذة جديدة. اكتب فيها بريدك وكلمة مرورك. تذهب كلمة المرور إلى Sony فقط ولا تصل إلى PSRelay أبدًا. يلزم ذلك مرة واحدة فقط.
The sign-in page needs a keyboard (or Windows' on-screen keyboard). Everything after it works with the controller again.|La page de connexion demande un clavier (ou le clavier visuel de Windows). Ensuite, tout se fait de nouveau à la manette.|Die Anmeldeseite braucht eine Tastatur (oder die Bildschirmtastatur von Windows). Danach geht alles wieder mit dem Controller.|تحتاج صفحة تسجيل الدخول إلى لوحة مفاتيح (أو لوحة مفاتيح Windows على الشاشة). بعدها يعمل كل شيء بوحدة التحكم مجددًا.
You sign in on your phone: scan a code, sign in on Sony's page, and paste the address it ends on. Your password goes only to Sony, never to PSRelay. You only need to do this once.|Vous vous connectez sur votre téléphone : scannez un code, connectez-vous sur la page de Sony et collez l'adresse où elle s'arrête. Votre mot de passe ne va qu'à Sony, jamais à PSRelay. Une seule fois suffit.|Du meldest dich am Handy an: Code scannen, auf Sonys Seite anmelden und die Adresse einfügen, auf der sie endet. Dein Passwort geht nur an Sony, nie an PSRelay. Das ist nur einmal nötig.|تسجل الدخول على هاتفك: امسح الرمز، وسجل الدخول في صفحة Sony، ثم الصق العنوان الذي تنتهي عنده. تذهب كلمة المرور إلى Sony فقط ولا تصل إلى PSRelay أبدًا. يلزم ذلك مرة واحدة فقط.
No phone to hand? You can sign in on the TV instead, with its on-screen keyboard.|Pas de téléphone sous la main ? Connectez-vous plutôt sur la TV, avec son clavier à l'écran.|Kein Handy zur Hand? Du kannst dich auch am TV anmelden, mit der Bildschirmtastatur.|لا يوجد هاتف قريب؟ يمكنك تسجيل الدخول على التلفاز بلوحة المفاتيح على الشاشة.
No PS5 answered on this network, and none with Remote Play was found on your PSN account.|Aucune PS5 n'a répondu sur ce réseau, et aucune avec la lecture à distance n'a été trouvée sur votre compte PSN.|Keine PS5 hat in diesem Netzwerk geantwortet, und in deinem PSN-Konto wurde keine mit Remote Play gefunden.|لم يستجب أي PS5 على هذه الشبكة، ولم يُعثر على PS5 مفعّل فيه اللعب عن بُعد في حساب PSN.
Add through PSN|Ajouter via PSN|Über PSN hinzufügen|إضافة عبر PSN
Already paired|Déjà associée|Schon gekoppelt|مقترن بالفعل
On your PSN account|Sur votre compte PSN|In deinem PSN-Konto|في حساب PSN لديك
Search again|Chercher encore|Erneut suchen|بحث مجددًا
Searching|Recherche|Suche läuft|جارٍ البحث
Nothing|Rien|Nichts|لا شيء
On, {}|Allumée, {}|An, {}|يعمل، {}
Rest mode, {}|Mode repos, {}|Ruhemodus, {}|وضع السكون، {}
{}, paired as “{}”|{}, associée sous « {} »|{}, gekoppelt als „{}“|{}، مقترن باسم «{}»
The PIN has 8 digits; you entered {}.|Le code a 8 chiffres ; vous en avez tapé {}.|Der Code hat 8 Ziffern; du hast {} eingegeben.|يتكون الرمز من 8 أرقام، وقد أدخلت {}.
While you play|Pendant le jeu|Beim Spielen|أثناء اللعب
Bitrate it learned|Débit appris|Gelernte Bitrate|معدل البت المتعلَّم
The highest bitrate your connection has held so far, for each PS5: at home and through PSN. Start over if your internet or router changed.|Le débit le plus haut que votre connexion a tenu jusqu'ici, pour chaque PS5 : à la maison et via PSN. Recommencez si votre Internet ou votre routeur a changé.|Die höchste Bitrate, die deine Verbindung bisher gehalten hat, je PS5: zu Hause und über PSN. Fang neu an, wenn sich Internet oder Router geändert haben.|أعلى معدل بت تحمّله اتصالك حتى الآن لكل PS5: في المنزل وعبر PSN. ابدأ من جديد إذا تغيّر الإنترنت أو جهاز التوجيه.
What your connection has held so far. Each stream starts from here.|Ce que votre connexion a tenu jusqu'ici. Chaque stream part de là.|Was deine Verbindung bisher gehalten hat. Jeder Stream beginnt hier.|ما تحمّله اتصالك حتى الآن. يبدأ كل بث من هنا.
Nothing yet. PSRelay learns it while you play.|Rien encore. PSRelay l'apprend pendant que vous jouez.|Noch nichts. PSRelay lernt es, während du spielst.|لا شيء بعد. يتعلمه PSRelay أثناء اللعب.
Nothing yet|Rien encore|Noch nichts|لا شيء بعد
Not yet|Pas encore|Noch nicht|ليس بعد
Start over|Recommencer|Neu anfangen|البدء من جديد
Home 40, PSN 25 Mbps|Maison 40, PSN 25 Mbps|Zuhause 40, PSN 25 Mbps|المنزل 40، PSN 25 Mbps
Home 40 Mbps|Maison 40 Mbps|Zuhause 40 Mbps|المنزل 40 Mbps
Forgotten. Your next stream starts from the Bitrate setting.|Oublié. Votre prochain stream part du paramètre Débit.|Vergessen. Dein nächster Stream beginnt bei der Einstellung Bitrate.|تم النسيان. يبدأ بثك القادم من إعداد معدل البت.
Couldn't save that.|Impossible d'enregistrer.|Speichern fehlgeschlagen.|تعذر الحفظ.
Your settings are back|Vos paramètres sont de retour|Deine Einstellungen sind zurück|عادت إعداداتك
On, off in Windows|Oui, coupé dans Windows|Ein, in Windows aus|يعمل، متوقف في Windows
Your screen can show HDR, but Windows has it off, so games look normal for now. Turn on Use HDR in Windows: Settings, System, Display.|Votre écran affiche le HDR, mais Windows l'a coupé : les jeux restent en couleurs normales. Activez Utiliser HDR dans Windows : Paramètres, Système, Écran.|Dein Bildschirm kann HDR, aber Windows hat es aus, also sehen Spiele normal aus. Schalte in Windows HDR verwenden ein: Einstellungen, System, Anzeige.|شاشتك تدعم HDR لكن Windows أوقفه، لذا تبدو الألعاب عادية الآن. شغّل «استخدام HDR» في Windows: الإعدادات، النظام، العرض.
Windows finds no screen that shows HDR, so On looks the same as Off here. 10-bit always asks the PS5 for HDR anyway: more detail in dark scenes, a little less punch.|Windows ne trouve aucun écran HDR : Oui et Non donnent ici la même image. 10 bits toujours demande quand même le HDR à la PS5 : plus de détails dans le noir, un peu moins d'éclat.|Windows findet keinen Bildschirm mit HDR, daher sehen Ein und Aus hier gleich aus. Immer 10 Bit fragt die PS5 trotzdem nach HDR: mehr Details in dunklen Szenen, etwas weniger Kraft.|لا يجد Windows شاشة تدعم HDR، لذا لا فرق هنا بين التشغيل والإيقاف. خيار 10 بت دائمًا يطلب HDR من PS5 على أي حال: تفاصيل أكثر في المشاهد المظلمة وحيوية أقل قليلًا.
Which microphone|Quel micro|Welches Mikrofon|أي ميكروفون
Automatic uses a DualSense's own when one is plugged in by USB, else Windows' default. If the one you choose isn't there, PSRelay goes back to Automatic.|Automatique prend celui d'une DualSense branchée en USB, sinon celui de Windows. Si celui que vous choisissez n'est pas là, PSRelay revient à Automatique.|Automatisch nimmt das eines per USB verbundenen DualSense, sonst das Standardmikrofon von Windows. Fehlt das gewählte, nutzt PSRelay wieder Automatisch.|«تلقائي» يستخدم ميكروفون DualSense الموصول عبر USB، وإلا فالميكروفون الافتراضي في Windows. إن لم يكن ما اخترته موجودًا يعود PSRelay إلى «تلقائي».
{} (not connected)|{} (non connecté)|{} (nicht verbunden)|{} (غير متصل)
Report saved|Rapport enregistré|Bericht gespeichert|تم حفظ التقرير
{} is on your Desktop, and its text is copied.|{} est sur votre Bureau, et son texte est copié.|{} liegt auf dem Desktop, und der Text ist kopiert.|{} على سطح المكتب، وتم نسخ نصه.
Open its folder|Ouvrir son dossier|Ordner öffnen|فتح مجلده
These PS5s are on your network. Choose the one to add.|Ces PS5 sont sur votre réseau. Choisissez celle à ajouter.|Diese PS5s sind in deinem Netz. Wähle die, die du hinzufügen willst.|أجهزة PS5 هذه على شبكتك. اختر ما تريد إضافته.
These PS5s are on your network. Choose the one to add. PS5s on your PSN account can be added from anywhere, without a code.|Ces PS5 sont sur votre réseau. Choisissez celle à ajouter. Les PS5 de votre compte PSN s'ajoutent de partout, sans code.|Diese PS5s sind in deinem Netz. Wähle die, die du hinzufügen willst. PS5s deines PSN-Kontos lassen sich von überall ohne Code hinzufügen.|أجهزة PS5 هذه على شبكتك. اختر ما تريد إضافته. يمكن إضافة أجهزة حساب PSN من أي مكان دون رمز.
Your PSN PS5s are below. Choose one to add it: it doesn't need to be on this network.|Les PS5 de votre compte PSN sont ci-dessous. Choisissez-en une : elle n'a pas besoin d'être sur ce réseau.|Unten stehen die PS5s deines PSN-Kontos. Wähle eine aus: Sie muss nicht in diesem Netz sein.|أجهزة PS5 في حساب PSN أدناه. اختر واحدًا لإضافته: لا يلزم أن يكون على هذه الشبكة.
No PS5 answered. Make sure it's on and on this network, or sign in to PSN (Your PS5s, PlayStation account) to add one from anywhere.|Aucune PS5 n'a répondu. Vérifiez qu'elle est allumée et sur ce réseau, ou connectez-vous au PSN (Vos PS5, compte PlayStation) pour en ajouter une de partout.|Keine PS5 hat geantwortet. Prüfe, ob sie an und in diesem Netz ist, oder melde dich bei PSN an (Deine PS5s, PlayStation-Konto), um eine von überall hinzuzufügen.|لم يستجب أي PS5. تأكد أنه يعمل وعلى هذه الشبكة، أو سجّل الدخول إلى PSN (أجهزة PS5 لديك، حساب PlayStation) لإضافة جهاز من أي مكان.
This PS5 is in rest mode. Turn it on first. Linking only works while it's on.|Cette PS5 est en veille. Allumez-la d'abord. L'association ne marche que si elle est allumée.|Diese PS5 ist im Ruhemodus. Schalte sie zuerst ein. Koppeln geht nur, wenn sie an ist.|هذا الـ PS5 في وضع السكون. شغّله أولًا. لا يعمل الربط إلا وهو يعمل.
Sign in to PSN first and PSRelay pairs the PS5 by itself. Without it, chiaki-ng's pairing window opens for the last step.|Connectez-vous d'abord au PSN et PSRelay associe la PS5 tout seul. Sinon, la fenêtre d'association de chiaki-ng s'ouvre pour la dernière étape.|Melde dich zuerst bei PSN an, dann koppelt PSRelay die PS5 selbst. Sonst öffnet sich für den letzten Schritt das Kopplungsfenster von chiaki-ng.|سجّل الدخول إلى PSN أولًا فيقرن PSRelay جهاز PS5 بنفسه. وإلا فستفتح نافذة الإقران في chiaki-ng للخطوة الأخيرة.
PSRelay finishes by itself once the PS5 is paired. Keep this screen open.|PSRelay termine tout seul une fois la PS5 associée. Gardez cet écran ouvert.|PSRelay macht den Rest, sobald die PS5 gekoppelt ist. Lass diesen Bildschirm offen.|يكمل PSRelay وحده بعد إقران PS5. أبقِ هذه الشاشة مفتوحة.
Shift|Maj|Umschalt|Shift
Capitals|Majuscules|Großbuchstaben|أحرف كبيرة
1400 bytes|1400 octets|1400 Byte|1400 بايت
1400 bytes; may be split|1400 octets, peuvent être coupés|1400 Byte, werden evtl. geteilt|1400 بايت، قد تُقسم
8 s|8 s|8 s|8 ث
Save|Enregistrer|Speichern|حفظ
Name|Nom|Name|الاسم
Your PS5's address|L'adresse de votre PS5|Die Adresse deiner PS5|عنوان PS5
The code your PS5 shows|Le code affiché par votre PS5|Der Code auf deiner PS5|الرمز الظاهر على PS5
Month before|Mois précédent|Voriger Monat|الشهر السابق
Month after|Mois suivant|Nächster Monat|الشهر التالي
Page before|Page précédente|Vorige Seite|الصفحة السابقة
Click to choose what it sends.|Cliquez pour choisir ce qu'il envoie.|Klicke, um zu wählen, was sie sendet.|انقر لاختيار ما يرسله.
Click one in the list or on the drawing.|Cliquez sur un bouton de la liste ou du dessin.|Klicke eine in der Liste oder in der Zeichnung an.|انقر زرًا في القائمة أو على الرسم.
Or click it in the list or on the drawing.|Ou cliquez dessus dans la liste ou sur le dessin.|Oder klicke sie in der Liste oder in der Zeichnung an.|أو انقره في القائمة أو على الرسم.
Or click it in the list.|Ou cliquez dessus dans la liste.|Oder klicke sie in der Liste an.|أو انقره في القائمة.
Default settings restored. Undo puts yours back.|Paramètres d'origine rétablis. Annuler remet les vôtres.|Standardeinstellungen wiederhergestellt. Rückgängig holt deine zurück.|تمت استعادة الإعدادات الافتراضية. تراجع يعيد إعداداتك.
During the stream, right-click for the Control Center.|Pendant le stream, clic droit pour le centre de contrôle.|Während des Streams öffnet ein Rechtsklick das Kontrollzentrum.|أثناء البث، انقر بالزر الأيمن لفتح مركز التحكم.
Testing…|Test en cours…|Test läuft…|جارٍ الاختبار…
Quickest, can tear|Le plus rapide, déchirures possibles|Am schnellsten, kann reißen|الأسرع، قد تتمزق الصورة
Steady, no tearing|Stable, sans déchirure|Gleichmäßig, ohne Risse|ثابت دون تمزق
Smoothest, a little later|Le plus fluide, un peu plus tard|Am flüssigsten, etwas später|الأكثر سلاسة مع تأخر بسيط
What the PS5 aimed for|Ce que visait la PS5|Ziel der PS5|ما استهدفه PS5
You marked this|Votre repère|Von dir markiert|علامتك
Not measured this time:|Non mesuré cette fois :|Diesmal nicht gemessen:|لم يُقس هذه المرة:
Last 14 days|14 derniers jours|Letzte 14 Tage|آخر 14 يومًا
List|Liste|Liste|القائمة
Home or PSN|Local ou PSN|Heimnetz oder PSN|المنزل أو PSN
New in v{}|Nouveau dans la v{}|Neu in v{}|الجديد في v{}
{} tries left|{} essais restants|noch {} Versuche|بقيت {} محاولات
1 try left|1 essai restant|noch 1 Versuch|بقيت محاولة واحدة
Trying again|Nouvel essai|Neuer Versuch|محاولة أخرى
try 2|essai 2|Versuch 2|المحاولة 2
Still trying. Choose Cancel to stop.|Essai en cours. Choisissez Annuler pour arrêter.|Versuche es noch. Wähle Abbrechen, um aufzuhören.|ما زال يحاول. اختر «إلغاء» للتوقف.
Your PS5 took too long to send its details|Votre PS5 a mis trop de temps à envoyer ses informations|Deine PS5 brauchte zu lange für ihre Angaben|استغرق PS5 وقتًا طويلًا لإرسال بياناته
PSN found the PS5 and it answered, but the details the video needs didn't come in time.|PSN a trouvé la PS5 et elle a répondu, mais les informations nécessaires à la vidéo ne sont pas arrivées à temps.|PSN hat die PS5 gefunden und sie hat geantwortet, aber die Angaben für das Video kamen nicht rechtzeitig.|عثر PSN على PS5 وردّ، لكن البيانات اللازمة للفيديو لم تصل في الوقت المناسب.
Try again: it usually works the next time.|Réessayez : cela marche en général la fois suivante.|Versuche es noch einmal: Beim nächsten Mal klappt es meistens.|حاول مجددًا: ينجح الأمر عادة في المرة التالية.
The stream ended before the PIN was entered.|Le stream s'est terminé avant la saisie du code PIN.|Der Stream endete, bevor die PIN eingegeben war.|انتهى البث قبل إدخال رمز PIN.
Connect again and type the PIN you use to log in on the PS5.|Reconnectez-vous et tapez le code PIN que vous utilisez sur la PS5.|Verbinde dich noch einmal und gib die PIN ein, mit der du dich an der PS5 anmeldest.|اتصل مجددًا واكتب رمز PIN الذي تستخدمه للدخول على PS5.
Your PS5's login PIN|Code PIN de connexion de votre PS5|Anmelde-PIN deiner PS5|رمز PIN للدخول إلى PS5
That wasn't the PIN. Try your PS5's login PIN again|Ce n'était pas le bon code. Retapez le code PIN de votre PS5|Das war nicht die PIN. Gib die Anmelde-PIN deiner PS5 noch einmal ein|لم يكن هذا الرمز صحيحًا. أعد كتابة رمز PIN للدخول إلى PS5
4 minutes|4 minutes|4 Minuten|4 دقائق
Too short to grade.|Trop court pour une note.|Zu kurz für eine Note.|أقصر من أن يُقيَّم.
Short|Court|Kurz|قصير
No drops|Aucune coupure|Keine Abbrüche|لا انقطاعات
PS5 aimed for 39 Mbps, above this graph|La PS5 visait 39 Mbps, au-dessus de ce graphique|Ziel der PS5: 39 Mbps, über dieser Grafik|كان هدف PS5 39 Mbps، فوق هذا الرسم
{}, against {}. Bitrate, minute by minute:|{}, contre {}. Débit, minute par minute :|{}, gegen {}. Bitrate, Minute für Minute:|{}، مقابل {}. معدل البت دقيقة بدقيقة:
2.5% of packets were lost on average. That's the network: Wi-Fi interference, distance, or a busy connection.|2.5% des paquets ont été perdus en moyenne. C'est le réseau : interférences Wi-Fi, distance ou connexion chargée.|Im Schnitt gingen 2.5% der Pakete verloren. Das liegt am Netz: WLAN-Störungen, Entfernung oder eine volle Leitung.|ضاع 2.5% من الحزم في المتوسط. السبب هو الشبكة: تداخل Wi-Fi أو المسافة أو اتصال مزدحم.
1.4 frames a minute couldn't be repaired and needed a fresh keyframe (a short freeze each). Plug this PC in and turn battery saver off, or use a cable.|1.4 images par minute n'ont pas pu être réparées et ont demandé une nouvelle image clé (un court gel à chaque fois). Branchez ce PC et désactivez l'économiseur de batterie, ou utilisez un câble.|1.4 Bilder pro Minute ließen sich nicht reparieren und brauchten ein neues Schlüsselbild (jedes Mal ein kurzes Stocken). Schließ diesen PC ans Netzteil an und schalte den Energiesparmodus aus, oder nimm ein Kabel.|تعذر إصلاح 1.4 إطار في الدقيقة واحتاجت إلى إطار رئيسي جديد (تجمد قصير كل مرة). صِل هذا الكمبيوتر بالكهرباء وأوقف موفّر البطارية، أو استخدم كابلًا.
1.4 frames a minute couldn't be repaired and needed a fresh keyframe (a short freeze each). Away from home, a lower bitrate (20-25 Mbps) and HEVC make that rarer.|1.4 images par minute n'ont pas pu être réparées et ont demandé une nouvelle image clé (un court gel à chaque fois). Loin de chez vous, un débit plus bas (20-25 Mbps) et HEVC rendent cela plus rare.|1.4 Bilder pro Minute ließen sich nicht reparieren und brauchten ein neues Schlüsselbild (jedes Mal ein kurzes Stocken). Unterwegs machen eine niedrigere Bitrate (20-25 Mbps) und HEVC das seltener.|تعذر إصلاح 1.4 إطار في الدقيقة واحتاجت إلى إطار رئيسي جديد (تجمد قصير كل مرة). خارج المنزل يجعل معدل بت أقل (20-25 Mbps) وHEVC ذلك أندر.
140 frames were dropped on this PC because drawing fell behind. Set Sharpening & scaling to Sharp or Off, and avoid opening other windows over the stream.|140 images ont été perdues sur ce PC car l'affichage a pris du retard. Réglez Netteté et échelle sur Net ou Non, et évitez d'ouvrir d'autres fenêtres par-dessus le stream.|140 Bilder gingen auf diesem PC verloren, weil das Zeichnen nicht nachkam. Stelle Schärfen und Skalieren auf Scharf oder Aus und öffne keine anderen Fenster über dem Stream.|سقط 140 إطارًا على هذا الكمبيوتر لأن الرسم تأخر. اضبط التوضيح والتكبير على حاد أو إيقاف، وتجنب فتح نوافذ أخرى فوق البث.
Your own mix|Votre mélange|Deine Mischung|مزيجك الخاص
Renamed to {}|Renommée en {}|Umbenannt in {}|تغيّر الاسم إلى {}
Signed in as {}|Connecté en tant que {}|Angemeldet als {}|تم تسجيل الدخول باسم {}
Added through PSN|Ajoutée par PSN|Über PSN hinzugefügt|أُضيف عبر PSN
Remote Play is off on this PS5|La lecture à distance est désactivée sur cette PS5|Remote Play ist auf dieser PS5 aus|اللعب عن بُعد متوقف على هذا الـ PS5
Waiting for Sony's page…|En attente de la page de Sony…|Warte auf Sonys Seite…|في انتظار صفحة Sony…
Checking and unpacking the update…|Vérification et décompression de la mise à jour…|Das Update wird geprüft und entpackt…|جارٍ فحص التحديث وفكّ ضغطه…
Your settings fit this PC|Vos réglages conviennent à ce PC|Deine Einstellungen passen zu diesem PC|إعداداتك تناسب هذا الحاسوب
Should carry {}|Devrait supporter {}|Reicht wohl für {}|يُفترض أن يكفي لـ {}
Too weak for a steady stream|Trop faible pour un stream stable|Zu schwach für einen stabilen Stream|أضعف من أن يحمل بثًا مستقرًا
This one is ready to play.|Celle-ci est prête à jouer.|Dieser ist spielbereit.|هذه جاهزة للعب.
Hardware video decoding isn't available right now, so this PC's processor is decoding instead. If another streaming app is open, close it fully and reconnect.|Le décodage vidéo matériel n'est pas disponible, donc le processeur de ce PC s'en charge. Si une autre application de streaming est ouverte, fermez-la complètement et reconnectez-vous.|Die Videodekodierung der Grafikkarte ist gerade nicht verfügbar, deshalb übernimmt der Prozessor. Falls eine andere Streaming-App offen ist, schließe sie ganz und verbinde dich neu.|فك ترميز الفيديو بالعتاد غير متاح الآن، لذلك يتولاه معالج هذا الحاسوب. إذا كان تطبيق بث آخر مفتوحًا فأغلقه تمامًا ثم أعد الاتصال.
Your graphics chip couldn't keep up with frame generation, so PSRelay turned it off for this stream.|Votre puce graphique ne suivait pas la génération d'images, donc PSRelay l'a désactivée pour ce stream.|Dein Grafikchip kam mit der Bildgenerierung nicht mit, deshalb hat PSRelay sie für diesen Stream ausgeschaltet.|لم تلحق شريحة الرسوميات بتوليد الإطارات، فأوقفه PSRelay في هذا البث.
Motion was uneven with Newest picture first, so PSRelay turned it off for this stream.|Le mouvement était irrégulier avec Image la plus récente d'abord, donc PSRelay l'a désactivé pour ce stream.|Die Bewegung war mit Neuestes Bild zuerst ungleichmäßig, deshalb hat PSRelay es für diesen Stream ausgeschaltet.|كانت الحركة غير منتظمة مع أحدث صورة أولًا، لذا أوقفه PSRelay لهذا البث.
Your graphics driver doesn't have what Newest picture first needs. A newer driver may.|Votre pilote graphique n'a pas ce qu'il faut pour Image la plus récente d'abord. Un pilote plus récent l'aura peut-être.|Deinem Grafiktreiber fehlt, was Neuestes Bild zuerst braucht. Ein neuerer Treiber hat es vielleicht.|برنامج تشغيل الرسوميات لديك لا يدعم ما يحتاجه أحدث صورة أولًا. قد يدعمه إصدار أحدث.
Your graphics chip couldn't keep up with {}, so PSRelay uses {} for now.|Votre puce graphique ne suivait pas {}, donc PSRelay utilise {} pour l'instant.|Dein Grafikchip kam mit {} nicht mit, deshalb nutzt PSRelay vorerst {}.|لم تلحق شريحة الرسوميات بـ {}، فيستخدم PSRelay {} في الوقت الحالي.
Your graphics chip is fast again, so PSRelay is back to {}.|Votre puce graphique est de nouveau rapide, donc PSRelay revient à {}.|Dein Grafikchip ist wieder schnell, deshalb nutzt PSRelay wieder {}.|عادت شريحة الرسوميات سريعة، فعاد PSRelay إلى {}.
{} PSRelay tried to reconnect 3 times.|{} PSRelay a essayé 3 fois de se reconnecter.|{} PSRelay hat 3 Mal versucht, neu zu verbinden.|{} حاول PSRelay إعادة الاتصال 3 مرات.
{} PSRelay's packets were still reaching it right up to the end, so this wasn't a network drop.|{} Les paquets de PSRelay lui parvenaient jusqu'à la fin : ce n'était donc pas une coupure du réseau.|{} Die Pakete von PSRelay kamen bis zuletzt an, es war also kein Netzausfall.|{} ظلت حزم PSRelay تصل إليه حتى النهاية، فلم يكن هذا انقطاعًا في الشبكة.
{}. Gave up after 3 reconnects.|{}. Abandon après 3 reconnexions.|{}. Nach 3 neuen Verbindungen aufgegeben.|{}. توقفت المحاولة بعد 3 مرات من إعادة الاتصال.
{}. Gave up after 3 tries to reconnect.|{}. Abandon après 3 essais de reconnexion.|{}. Nach 3 Versuchen aufgegeben.|{}. توقفت المحاولة بعد 3 محاولات لإعادة الاتصال.
{}. Turn it off, then choose Try now|{}. Désactivez-le, puis choisissez Réessayer|{}. Schalte es aus und wähle dann Jetzt versuchen|{}. أوقفه ثم اختر «حاول الآن»
{} needs pairing on this network first: press Up on home, then Add a PS5.|{} doit d'abord être associée sur ce réseau : appuyez sur Haut à l'accueil, puis Ajouter une PS5.|{} muss zuerst in diesem Netz gekoppelt werden: Drücke auf der Startseite nach oben und dann PS5 hinzufügen.|يجب إقران {} على هذه الشبكة أولًا: اضغط أعلى في الشاشة الرئيسية ثم «إضافة PS5».
{} isn't on your PSN account, or Remote Play is off on it (PS5: Settings → System → Remote Play).|{} n'est pas sur votre compte PSN, ou la lecture à distance y est désactivée (PS5 : Paramètres → Système → Lecture à distance).|{} ist nicht in deinem PSN-Konto, oder Remote Play ist dort aus (PS5: Einstellungen → System → Remote Play).|{} ليس في حساب PSN الخاص بك، أو أن اللعب عن بُعد متوقف عليه (PS5: الإعدادات ← النظام ← اللعب عن بُعد).
{} is on this network. Link it once with the code from the PS5 to play it here.|{} est sur ce réseau. Liez-la une fois avec le code affiché par la PS5 pour y jouer ici.|{} ist in diesem Netz. Verknüpfe sie einmal mit dem Code der PS5, um hier zu spielen.|{} على هذه الشبكة. اربطه مرة واحدة بالرمز الذي يعرضه PS5 لتلعب هنا.
PSRelay's settings file was damaged, so it started with default settings. The old file was kept as {}.|Le fichier de réglages de PSRelay était abîmé : PSRelay a démarré avec les réglages par défaut. L'ancien fichier est gardé sous {}.|Die Einstellungsdatei von PSRelay war beschädigt, deshalb gelten die Standardwerte. Die alte Datei liegt noch unter {}.|كان ملف إعدادات PSRelay تالفًا، فبدأ بالإعدادات الافتراضية. حُفظ الملف القديم باسم {}.
PSRelay couldn't read its settings file ({}). Close and reopen PSRelay to try again. If you change a setting first, your old settings are kept as a config.bad file next to it.|PSRelay n'a pas pu lire son fichier de réglages ({}). Fermez et rouvrez PSRelay pour réessayer. Si vous changez un réglage avant, les anciens sont gardés à côté dans un fichier config.bad.|PSRelay konnte seine Einstellungsdatei nicht lesen ({}). Schließe und öffne PSRelay, um es noch einmal zu versuchen. Änderst du vorher etwas, bleiben die alten Einstellungen daneben als config.bad.|تعذّر على PSRelay قراءة ملف إعداداته ({}). أغلق PSRelay وافتحه للمحاولة مجددًا. إذا غيّرت إعدادًا قبل ذلك فستُحفظ إعداداتك القديمة بجانبه في ملف config.bad.
The download is bigger than the release says, so it wasn't installed. Try again later.|Le téléchargement est plus gros qu'annoncé, il n'a donc pas été installé. Réessayez plus tard.|Der Download ist größer als angegeben und wurde nicht installiert. Versuche es später noch einmal.|حجم التنزيل أكبر من المعلن، لذلك لم يُثبَّت. حاول لاحقًا.
Couldn't tell which network adapter reaches the PS5; packet size left unchanged.|Impossible de savoir quelle carte réseau atteint la PS5 ; la taille des paquets reste inchangée.|Unklar, welcher Netzwerkadapter die PS5 erreicht; die Paketgröße bleibt gleich.|تعذّر تحديد محوّل الشبكة الذي يصل إلى PS5، فبقي حجم الحزم كما هو.
MTU must be a number, like 1450.|Le MTU doit être un nombre, comme 1450.|Die MTU muss eine Zahl sein, etwa 1450.|يجب أن تكون قيمة MTU رقمًا، مثل 1450.
`;
