-- --------------------------------------------------------
-- Host:                         127.0.0.1
-- Server version:               8.4.2 - MySQL Community Server - GPL
-- Server OS:                    Win64
-- HeidiSQL Version:             12.17.0.7270
-- --------------------------------------------------------

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET NAMES utf8 */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

-- Dumping structure for table acore_world.quest_greeting_locale
DROP TABLE IF EXISTS `quest_greeting_locale`;
CREATE TABLE IF NOT EXISTS `quest_greeting_locale` (
  `ID` int unsigned NOT NULL DEFAULT '0',
  `type` tinyint unsigned NOT NULL DEFAULT '0',
  `locale` varchar(4) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `Greeting` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `VerifiedBuild` int DEFAULT NULL,
  PRIMARY KEY (`ID`,`type`,`locale`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.quest_greeting_locale: ~75 rows (approximately)
DELETE FROM `quest_greeting_locale`;
INSERT INTO `quest_greeting_locale` (`ID`, `type`, `locale`, `Greeting`, `VerifiedBuild`) VALUES
	(234, 0, 'deDE', 'In Westfall hat sich Ã¼ble Verderbnis eingeschlichen. WÃ¤hrend ich auf dem Schlachtfeld von Lordaeron meine Pflicht tat, wurden diese anstÃ¤ndig gefÃ¼hrten HÃ¶fe Ã¼berfallen und zu Schlupfwinkeln fÃ¼r SchlÃ¤ger und MÃ¶rder umfunktioniert. Die Volksmiliz ist auf Eure Hilfe angewiesen.', 0),
	(235, 0, 'deDE', 'Willkommen in unserer bescheidenen HÃ¼tte! Wir freuen uns Ã¼ber jedes freundliche Gesicht. Und Ihr habt so starke Arme. Mein Mann und ich sind stÃ¤ndig auf der Suche nach jemandem, der uns auf dem Hof hilft. Jetzt, wo die ganzen guten Leute weg sind, ist es nicht einfach, krÃ¤ftige Helfer zu bekommen.', 0),
	(238, 0, 'deDE', 'Manchmal denke ich, eine groÃŸe dunkle Wolke schwebt Ã¼ber uns, aus der UnglÃ¼ck auf uns herabregnet. Erst werden wir von unserem Land vertrieben und jetzt kommen wir noch nicht einmal aus Westfall weg. Alles liegt im Argen. Es muss etwas geschehen.', 0),
	(239, 0, 'deDE', 'Abenteuer in LÃ¤ndern so nah und so fern $BVerschiedene Leute, wir treffen sehr gern $BDocht wollt Ihr eine Frage stellen $BMÃ¼sst Ihr zuerst \'ne einfache Aufgabe erfÃ¼llen!', 0),
	(240, 0, 'deDE', 'Ach je, es ist auch ohne diese neuen Probleme schon schwer genug, hier fÃ¼r Ordnung zu sorgen! Ich hoffe, Ihr bringt gute Neuigkeiten, $N...', 0),
	(241, 0, 'deDE', 'He, mein Freund. Man nennt mich Remy. Ich komme aus dem Rotkammgebirge im Osten und bin auf der Suche nach interessanten... GeschÃ¤ften, interessanten... GeschÃ¤ften. Habt Ihr vielleicht welche... vielleicht welche?', 0),
	(261, 0, 'deDE', 'Seid gegrÃ¼ÃŸt. Ihr seht aus wie $Gein Mann:eine Frau; $Gder:die; weiÃŸ, was $Ger:sie; will... habt Ihr mit der Armee von Sturmwind zu tun?', 0),
	(265, 0, 'deDE', 'Ich spÃ¼rte schon seit geraumer Zeit, dass Ihr kommen wÃ¼rdet, $N. Es stand in den Sternen geschrieben.', 0),
	(272, 0, 'deDE', 'Hallo, hallo! Willkommen in meiner KÃ¼che, $Gmein Herr:meine Dame;! Hier werden all die kÃ¶stlichen Delikatessen der Taverne Zum roten Raben zubereitet. Ah, riecht nur das wunderbare Aroma!', 0),
	(278, 0, 'deDE', 'Hallo, $Gwerter Herr:werte Dame;. Nehmt Platz und esst etwas, wenn Ihr Hunger habt. Und keine Sorge, ich bin zwar mit meiner Handarbeit beschÃ¤ftigt, aber ich hÃ¶re Euch gut zu...', 0),
	(342, 0, 'deDE', 'Seid gegrÃ¼ÃŸt, $N! Willkommen in meinem bescheidenen Garten. Das Wetter ist in letzter Zeit wirklich vorzÃ¼glich. Lasst uns hoffen, dass es bis zur Ernte anhÃ¤lt.', 0),
	(344, 0, 'deDE', 'Wer ist $Gdieser:diese; $C, $Gder:die; sich vor das Gericht von Seenhain im KÃ¶nigreich Sturmwind begibt? Sagt, was Euer Anliegen in dieser Stadt ist, $R. Die Bedrohung des KÃ¶nigreichs durch die Orcs ist zu groÃŸ, um Zeit mit einem GeplÃ¤nkel zu vergeuden.', 0),
	(381, 0, 'deDE', 'GrÃ¼ÃŸe, $C. Wenn Ihr aus geschÃ¤ftlichen GrÃ¼nden hier seid, so schnappt Euch ein Bier und dann reden wir.', 0),
	(382, 0, 'deDE', 'Ich habe keine Zeit zum Schwatzen, doch wenn Ihr gewillt seid, uns im Kampf gegen die Orcs beizustehen, dann finden wir schon etwas fÃ¼r Euch zu tun.', 0),
	(392, 0, 'deDE', 'Erschreckt nicht, $R. Ich bin seit langem schon aus diesem Land geschieden, aber ich habe nicht vor, Euresgleichen Schaden zuzufÃ¼gen. Ich habe in meinem Leben zu viel Tod gesehen. Mein einziger Wunsch ist der nach Frieden. Vielleicht kÃ¶nnt Ihr mir dabei helfen.', 0),
	(415, 0, 'deDE', 'He, $GKumpel:Maidlein;, kÃ¶nntet Ihr mir wohl bei einer Sache unter die Arme greifen? Ich stecke wirklich in der Klemme...', 0),
	(464, 0, 'deDE', 'GrÃ¼ÃŸe, $C. Schlimme Zeiten sind dies, $Gmein Freund:meine Freundin;, denn unsere Stadt wird belagert! Die Orcs des Schwarzfelsklans greifen von der Burg Steinwacht aus an, die Schattenfellgnolle bedrohen den Ilgalar-Turm und das Rotkammgnollrudel gewinnt an StÃ¤rke. Ich hoffe, Ihr hattet nicht vor, hier Urlaub zu machen...', 0),
	(633, 0, 'deDE', 'Dunkle Zeiten sind Ã¼ber uns hereingebrochen, $C... Nicht mehr lange, und wir werden alles verlieren... wenn das Licht alle verlÃ¤sst, auÃŸer jenen, die wahrhaftig unter dem Lichte wandeln.', 0),
	(656, 0, 'deDE', 'Ãœberall waren Diebe!$B$BEs war schrecklich. Die HÃ¶hle stÃ¼rzte Ã¼ber uns ein. Ich glaube, die Bergarbeiter sind alle tot, darunter auch mein Bruder, der GroÃŸknecht.', 0),
	(661, 0, 'deDE', 'Seid gegrÃ¼ÃŸt. Was habt Ihr mit der Familie Treuwein zu tun? Wollt Ihr die Treuweins im Kampf gegen die Untoten unterstÃ¼tzen?', 0),
	(714, 0, 'deDE', 'GrÃ¼ÃŸe, $C! Herrlicher Tag zum Jagen, meint Ihr nicht auch? Ich selbst hatte bereits ziemliches GlÃ¼ck mit den Ebern. MÃ¶chtet Ihr es auch versuchen?', 0),
	(733, 0, 'deDE', 'Passt auf, was Ihr hier tut, $GSÃ¶hnchen:MÃ¤del;. Ihr gehÃ¶rt zwar nicht zu unserer Truppe, aber das bedeutet nicht, dass ich Euch nicht Ã¼bers Knie lege, wenn Ihr aus der Reihe tanzt!', 0),
	(737, 0, 'deDE', 'Ah, guten Tag. Mir scheint, Ihr seid einem kleinen Zusatzverdienst nicht abgeneigt, hmmm? Ich kann es an Euren Augen erkennen. Mein Name ist Mogul Kebok, Vorarbeiter der Unternehmungen in Azeroth, und wenn Ihr auf Reichtum aus seid, dann kann ich da vielleicht etwas arrangieren.', 0),
	(773, 0, 'deDE', '$C, eh? Ich bin Krazek, SekretÃ¤r von Baron Revilgaz. Ich weiÃŸ Ã¼ber alles Bescheid, das in diesem Dschungel und darÃ¼ber hinaus vor sich geht. Vielleicht mÃ¶chtet Ihr den aktuellen Ã–lpreis in Ratschet wissen? Nein? Oder sucht Ihr vielleicht Arbeit? Da kann ich Euch helfen.', 0),
	(786, 0, 'deDE', 'Seid gegrÃ¼ÃŸt, $GJungchen:MÃ¤del;. Mein Name ist Grelin WeiÃŸbart. Ich soll untersuchen, welche Bedrohung von den Trollen im Eisklammtal ausgeht, deren Zahl stÃ¤ndig anwÃ¤chst. Was ich festgestellt habe? Naja, es ist schon etwas besorgniserregend...', 0),
	(823, 0, 'deDE', 'Guten Tag, $C. Normalerweise wÃ¼rde ich jetzt meine Runde machen und die Leute von Sturmwind beschÃ¼tzen, doch viele der Wachen von Sturmwind kÃ¤mpfen in fremdem Landen. Daher mache ich jetzt hier Vertretung und setze Kopfgelder aus, wo ich doch eigentlich lieber auf Patrouille sein wÃ¼rde...', 0),
	(1071, 0, 'deDE', 'Ich habe mit der Zeit gelernt, dass es keine langweiligen AuftrÃ¤ge gibt. Der Schutz des ThandolÃ¼bergangs hÃ¤tte eine leichte Aufgabe sein sollen. Aber da der Hauptteil der Armee an der Seite der Allianz kÃ¤mpft, wurden wir hier Ã¼berwÃ¤ltigt und Dun Modr fiel.', 0),
	(1092, 0, 'deDE', 'Seid gegrÃ¼ÃŸt, $n.', 0),
	(1105, 0, 'deDE', 'Wisst Ihr, eigentlich wollte ich ja Ausgrabungsleiter werden. Aber da ich von jeher gut mit Zahlen umgehen konnte, beschloss die Gilde, dass ich am besten fÃ¼r die Buchhaltung geeignet sei! An jedem Tag meiner Jugend hieÃŸ es Lernen, Lernen und noch mal Lernen...', 0),
	(1239, 0, 'deDE', 'Wenn Ihr gewillt seid, Euch Geschichten anzuhÃ¶ren, die Eure Knochen zum Schlottern bringen und Euch das FÃ¼rchten lehren werden, dann holt Euch etwas zu trinken und setzt Euch hin...', 0),
	(1284, 0, 'deDE', 'Seid gegrÃ¼ÃŸt, $n.', 0),
	(1343, 0, 'deDE', 'Na, wenn das nicht $Gein junger, wilder:eine junge, wilde; $C ist, $Gden:die; zweifellos ErzÃ¤hlungen Ã¼ber meine Taten auf dem Schlachtfeld hierher gefÃ¼hrt haben!$B$BLeider ist jetzt keine Zeit fÃ¼r groÃŸe Geschichten, denn es gilt bedeutende Taten zu vollbringen! Wenn Ihr also auf Ruhm aus seid, dann ist Euch das GlÃ¼ck heute hold...', 0),
	(1344, 0, 'deDE', 'Auch wenn es in diesen Ruinen zurzeit recht ruhig ist, bin ich doch davon Ã¼berzeugt, dass das nicht lange andauern wird. In der Zwischenzeit kann ich jemanden wie Euch jedoch gut gebrauchen. MÃ¶chtet Ihr die Forschergilde der Zwerge unterstÃ¼tzen?', 0),
	(1356, 0, 'deDE', 'Ich bin mit einer Ã¤uÃŸerst bedeutenden Aufgabe beschÃ¤ftigt. AusgrabungsleitergeschÃ¤fte. Sofern Ihr mir daher nicht etwas mindestens ebenso Wichtiges zu sagen habt, was ich bezweifeln mÃ¶chte, mÃ¼sst Ihr mich schon entschuldigen.', 0),
	(1374, 0, 'deDE', 'Verflucht sei die Brauerliga! Die Leute kÃ¶nnen sich die besten Zutaten besorgen, wÃ¤hrend wir uns hier verzweifelt ein bisschen Hopfen und Getreide zusammenkratzen mÃ¼ssen!$B$BWie gern wÃ¼rde ich denen als Ausgleich ein bisschen bittere Medizin zu schlucken geben...', 0),
	(1377, 0, 'deDE', 'Nicht jeder kann einen Dampfpanzer fahren. DafÃ¼r braucht man einen eisernen Griff und Nerven wie Drahtseile... Zum GlÃ¼ck besitze ich beides! Wie steht es mit Euch? Traut Ihr Euch? MÃ¶chtet Ihr es mir beweisen?', 0),
	(1428, 0, 'deDE', 'Seid gegrÃ¼ÃŸt, $n.', 0),
	(1495, 0, 'deDE', 'Seid gegrÃ¼ÃŸt, $C. Seid wachsam, wenn Ihr nach Osten zum Bollwerk reist. Aktuellen SpÃ¤hermeldungen zufolge ist in dem Bereich eine erhÃ¶hte AktivitÃ¤t der GeiÃŸel zu verzeichnen. Hier ist also Vorsicht geboten.', 0),
	(1499, 0, 'deDE', 'He, Ihr da! Ich hÃ¤tte da ein paar Aufgaben zu vergeben und muss unbedingt kurz erklÃ¤ren, wie auÃŸerordentlich wichtig sie sind. HÃ¶rt gut zu.', 0),
	(1500, 0, 'deDE', 'Ich hoffe, Ihr seid den UmstÃ¤nden entsprechend wohlauf.$B$BNehmt doch hier Platz und lauscht meiner Geschichte. NatÃ¼rlich ist es eine TragÃ¶die, aber hoffentlich eine, die am Ende gerÃ¤cht wird!', 0),
	(1515, 0, 'deDE', 'Der scharlachrote Kreuzzug rÃ¼ckt unserer Heimat nÃ¤her. Die tÃ¶richten Eiferer erkennen nicht, dass die treuen Diener der dunklen FÃ¼rstin alles tun werden, um sie zu tÃ¶ten.', 0),
	(1518, 0, 'deDE', 'Die dunkle FÃ¼rstin hat die Herausforderung gestellt. Es liegt an uns, sie anzunehmen.', 0),
	(1646, 0, 'deDE', 'Seid gegrÃ¼ÃŸt, ich bin Baros Alexston, Stadtarchitekt von Sturmwind.', 0),
	(1719, 0, 'deDE', 'Hier drÃ¼ben, nutzloses Pack...! Wenn Ihr etwas Sinnvolles tun wollt, dann hÃ¶rt genau zu!', 0),
	(1738, 1, 'deDE', 'Diese Schriftrollensammlung enthÃ¤lt verschiedene logistische und strategische Informationen sowie kodierte Nachrichten.', 0),
	(1748, 0, 'deDE', 'Ich bin Bolvar Fordragon, Hochlord von Sturmwind.', 0),
	(1937, 0, 'deDE', 'Die dunkle FÃ¼rstin hat die Herausforderung gestellt. Jetzt liegt es an der KÃ¶niglichen Apothekervereinigung, eine neue Seuche zu entwickeln. Wir werden Arthas und seine jÃ¤mmerliche Armee in die Knie zwingen.', 0),
	(1938, 0, 'deDE', 'Die Kirin Tor haben meine Warnungen in den Wind geschlagen! Die Allianz ist ein Schwindel. Arugal ist ein tollkÃ¼hner Dummkopf.', 0),
	(1950, 0, 'deDE', 'Mein Bruder und ich sind in wichtiger Mission unterwegs, aber wir sind in diesem Bauernhaus festgenagelt. Die Todespirscher brauchen Eure Hilfe.', 0),
	(1952, 0, 'deDE', 'Hallo, $C. Da Ihr hier seid, wisst Ihr ja wohl, dass der Silberwald voll von unseren Feinden ist. Um zu Ã¼berleben m', 0),
	(2080, 0, 'deDE', 'Die Entstehung von Teldrassil war ein groÃŸer Erfolg, doch jetzt muss sich die Welt neu orientieren, um wieder ins Gleichgewicht zu finden.', 0),
	(2086, 0, 'deDE', 'Seid gegrÃ¼ÃŸt, $n.', 0),
	(2094, 0, 'deDE', 'Seid gegrÃ¼ÃŸt, $C. Ich befinde mich gerade in einer etwas misslichen Lage, ich habe fast keine BÃ¤lge mehr.', 0),
	(2121, 0, 'deDE', 'Informationen... Mit unseren SpÃ¤hern und Agenten haben wir den Informationsfluss in Lordaeron in der Hand. Bewegungen der GeiÃŸel, ihre Stellungen, nichts entgeht unseren wachsamen Augen...', 0),
	(2215, 0, 'deDE', 'Um der dunklen FÃ¼rstin und Varimathras zu dienen, mÃ¼ssen wir gegen die menschliche Plage vorgehen.', 0),
	(2216, 0, 'deDE', 'Wir stehen kurz vor der Entwicklung der neuen Seuche, nach der unsere dunkle FÃ¼rstin so dringend verlangt.', 0),
	(2263, 0, 'deDE', 'Ich hoffe, Ihr seid zum Arbeiten hergekommen, $C. Wir haben viel zu tun und von der Horde, dem Syndikat und den Ogern kÃ¶nnen wir keine Hilfe erwarten.', 0),
	(2498, 0, 'deDE', 'Was, Was?! Wir mÃ¼ssen alle einen Profit machen... und das geht nicht, wenn wir nur dumm herumstehen.', 0),
	(2501, 0, 'deDE', 'Eh! Lust auf eine Runde Fingerhakeln?', 0),
	(2700, 0, 'deDE', 'Wir auf der Zuflucht halten eines der letzten Gebiete von Stromgarde im Arathihochland. Aber wir werden zusehends bedrÃ¤ngt...$B$BWenn Ihr Neuigkeiten bringt, dann hoffentlich gute.', 0),
	(2706, 0, 'deDE', 'Dank des KriegshÃ¤uptlings verbleibt selbst in den Ruinen unseres alten GefÃ¤ngnisses noch Hoffnung, und die Horde erhebt sich erneut.', 0),
	(2713, 1, 'deDE', 'Dieses Holzbrett bietet Platz fÃ¼r primitive Steckbriefe.', 0),
	(2785, 0, 'deDE', 'Weg da! Bleibt zurÃ¼ck! Ich habe ein Paket Sprengpulver und zÃ¶gere nicht, es zu benutzen! Ich sprenge uns alle in die Luft!$B$BOh, Verzeihung. Ich dachte, Ihr wÃ¤ret jemand anderes...', 0),
	(2786, 0, 'deDE', 'Willkommen bei \'Knochengriffs Runen und Verdamnisse\', $C. Ihr dÃ¼rft Euch umsehen, aber bitte fasst nichts an', 0),
	(2817, 0, 'deDE', 'Ihr mÃ¼sst in Schwierigkeiten sein, wenn Ihr dieses Ã–dland durchstreift, $C. In Schwierigkeiten wie ich.$B$BOder vielleicht seid Ihr auch nur verrÃ¼ckt. VerrÃ¼ckt wie ich.', 0),
	(2860, 0, 'deDE', 'Es war ein ziemlich spektakulÃ¤rer Abgang, kann ich Euch sagen, $C. Wir haben alles gegriffen, was nicht niet- und nagelfest war. Darum haben wir jetzt ein paar VorrÃ¤te Ã¼brig.', 0),
	(2910, 0, 'deDE', 'Die Bastarde haben sich nachts auf uns gestÃ¼rzt, nachdem wir ordentlich gezecht hatten. Sonst hÃ¤tten wir sie leicht Ã¼berwÃ¤ltigt, das ist mal sicher.$B$BJetzt sind alle tot... bis auf einige wenige von uns.', 0),
	(2920, 0, 'deDE', 'He, hallo, $N.$B$BLotwil ist nicht gerade der aufmerksamste Boss, den ich je hatte. Manchmal ist er ziemlich in seine Arbeit vertieft. Dann kriegen sein Untergebenen nichts zu essen oder werden nicht bezahlt.$B$B<Lucien sieht Lotwil missbilligend an.>$B$BAber deshalb solltet Ihr nicht leiden mÃ¼ssen.', 0),
	(2921, 0, 'deDE', 'Wie gut, dass Ihr vorbeikommt, $C.$B$BIch heiÃŸe Lotwil Veriatus, GrÃ¼ndungsmitglied der Erleuchteten Versammlung fÃ¼r Arkanologie, Alchimie und Ingenieurwissenschaften: Unser Streben ist, die hohen Wissenschaften von Azeroth zu einer umfassenden Schule zu verschmelzen.', 0),
	(3188, 0, 'ruRU', 'Ð•ÑÐ»Ð¸ Ñ‚Ñ‹ Ñ…Ð¾Ñ‡ÐµÑˆÑŒ Ð¿Ð¾Ð³Ð¾Ð²Ð¾Ñ€Ð¸Ñ‚ÑŒ Ð¾ Ñ‡ÐµÐ¼-Ñ‚Ð¾, |3-6($c)... Ñ‚Ð¾, Ð·Ð°Ñ…Ð¾Ð´Ð¸, Ð¿Ð¾ÑÐ¸Ð´Ð¸ ÑÐ¾ Ð¼Ð½Ð¾Ð¹.', 0),
	(3390, 0, 'esES', 'Los BaldÃ­os cuentan con una gran riqueza de sustancias de las que nosotros, los boticarios de Lordaeron, podemos aprovecharnos.', 47014),
	(3390, 0, 'esMX', 'Los BaldÃ­os cuentan con una gran riqueza de sustancias de las que nosotros, los boticarios de Lordaeron, podemos aprovecharnos.', 47014),
	(5638, 0, 'esES', 'Tengo muchas cosas que hacer por aquÃ­ en Desolace, $N. Roetten quiere que recojamos algunos componentes para uno de nuestros clientes y buscar alguno de esos objetos perdidos.$b$bViÃ©ndote que estÃ¡s aquÃ­ para ayudar. Â¿Por quÃ© no empezamos?', NULL),
	(5638, 0, 'esMX', 'Tengo muchas cosas que hacer por aquÃ­ en Desolace, $N. Roetten quiere que recojamos algunos componentes para uno de nuestros clientes y buscar alguno de esos objetos perdidos.$b$bViÃ©ndote que estÃ¡s aquÃ­ para ayudar. Â¿Por quÃ© no empezamos?', NULL),
	(22292, 0, 'ruRU', 'Ð¡Ð²ÐµÑ‚ ÐµÑ‰Ñ‘ Ð½Ðµ Ð²Ð¾ÑÑÐ¸ÑÐ» Ð½Ð°Ð´ Ð¡ÐºÐµÑ‚Ñ‚Ð¸ÑÐ¾Ð¼.', 0);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
