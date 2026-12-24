"""The EuroLeague's award winners since 2004-05, each with the page that confirms it.

A winner is `(name, code, club, source, confirmed)`: `name` as "First Last" without accents; `code` our player
code (the coach code for Coach of the Year), None when we have no page for the person; `club` our club code, or the
club's name when it has none; `source` the page that names this winner for this award and season; `confirmed` False
when only Wikipedia names them (the source is then its article).

The sources are the league's own announcements and season award pages (the older ones in the Internet Archive's
copies), later league articles that list the earlier winners, and Eurohoops where no league page could be opened.
Seasons are start years. 2019-20 was stopped and gave no awards.
"""

AWARDS = {
    'mvp': 'MVP', 'f4mvp': 'Final Four MVP', 'first': 'All-EuroLeague First Team', 'second': 'All-EuroLeague Second Team',
    'defender': 'Best Defender', 'rising': 'Rising Star', 'scorer': 'Top Scorer', 'coach': 'Coach of the Year',
}
FIRST = 2004
NOT_AWARDED = {2019}

_ARCHIVE = 'https://web.archive.org/web/'
_LEAGUE = 'https://www.euroleaguebasketball.com/en/news/'
_EUROHOOPS = 'https://www.eurohoops.net/en/euroleague/'

# AWARDS_y: a season's award page; TEAM1_y: the announcement of the season's teams (often with the other winners)
AWARDS_2004 = _ARCHIVE + '20170320145330/http://www.euroleague.net/competition/awards/awards-2004-05'
AWARDS_2005 = _ARCHIVE + '20160304030726/http://www.euroleague.net/competition/awards/awards-2005-06'
TEAM1_2005 = _ARCHIVE + '20100117230916/http://www.euroleague.net/final-four/prague-2006/main-page/i/22508/1929'
AWARDS_2006 = _ARCHIVE + '20160304042212/http://www.euroleague.net/competition/awards/awards-2006-07'
TEAM1_2006 = _ARCHIVE + '20090809170719/http://www.euroleague.net/news/i/12172/180/all-euroleague-team-mvp-announced'
AWARDS_2007 = _ARCHIVE + '20160304051555/http://www.euroleague.net/competition/awards/awards-2007-08'
TEAM1_2007 = _ARCHIVE + '20160305095936/http://www.euroleague.net/news/i/31740/2007-08-all-euroleague-mvp-announced'
AWARDS_2008 = _ARCHIVE + '20170223214139/http://www.euroleague.net/competition/awards/awards-2008-09'
F4MVP_2008 = _EUROHOOPS + '238264/the-final-four-mvps/10/'
TEAM1_2008 = _ARCHIVE + '20181211185857/http://www.euroleague.net/final-four/berlin-2009/main-page/i/49161/2008-09-all-euroleague-mvp-announced'
AWARDS_2009 = _ARCHIVE + '20170224054814/http://www.euroleague.net/competition/awards/awards-2009-10'
TEAM1_2009 = _ARCHIVE + '20181207045832/http://www.euroleague.net/final-four/paris-2010/main-page/i/71489/mvp-and-all-euroleague-team-2009-10'
AWARDS_2010 = _ARCHIVE + '20170515200836/http://www.euroleague.net/competition/awards/awards-2010-11'
TEAM1_2010 = _ARCHIVE + '20211016063100/https://www.euroleague.net/news/i/85423/mvp-diamantidis-heads-2010-11-all-euroleague-first-team'
AWARDS_2011 = _ARCHIVE + '20170515200646/http://www.euroleague.net/competition/awards/awards-2011-12'
TEAM1_2011 = _ARCHIVE + '20210124195101/https://www.euroleague.net/news/i/97521/2011-12-all-euroleague-first-second-teams-announced'
AWARDS_2012 = _ARCHIVE + '20170515200841/http://www.euroleague.net/competition/awards/awards-2012-13'
TEAM1_2012 = _ARCHIVE + '20220117074906/https://www.euroleague.net/news/i/113030/2012-13-all-euroleague-first-and-second-teams-announced'
AWARDS_2013 = _ARCHIVE + '20170515200846/http://www.euroleague.net/competition/awards/awards-2013-14'
TEAM1_2013 = _ARCHIVE + '20190823215754/https://www.euroleague.net/news/i/136869/2013-14-all-euroleague-first-and-second-teams-announced'
AWARDS_2014 = _ARCHIVE + '20171026145620/http://www.euroleague.net/competition/awards/awards-2014-15'
TEAM1_2014 = _ARCHIVE + '20201127123727/https://www.euroleague.net/news/i/5xtj7vjfuokfw7g8/all-euroleague-first-and-second-teams-announced'
COACH_2015 = _ARCHIVE + '20190921023653/https://www.euroleague.net/news/i/73v36m9xpgb6o9r6/cska-s-dimitris-itoudis-is-voted-alexander-gomelskiy-coach-of-the-year'
DEFENDER_2015 = _ARCHIVE + '20201116140000/https://www.euroleague.net/news/i/6uxl5y5lm8ij4t7q'
F4MVP_2015 = _ARCHIVE + '20201116035733/https://www.euroleague.net/final-four/berlin-2016/news/i/6vv9xlr95xxqfeoh/de-colo-celebrates-title-as-final-four-mvp'
TEAM1_2015 = _ARCHIVE + '20210127123940/https://www.euroleague.net/news/i/6v4al5q8hnkaud7d'
COACH_2016 = _ARCHIVE + '20201106111755/https://www.euroleague.net/news/i/7xpxeex6qtgu8r6p'
F4MVP_2016 = _ARCHIVE + '20201111221038/https://www.euroleague.net/news/i/7tqerufeft668lf8/udoh-caps-historic-final-four-with-mvp-award'
TEAM1_2016 = _ARCHIVE + '20201112031406/https://www.euroleague.net/news/i/7svd7bevhvxpms6h'
COACH_2017 = _ARCHIVE + '20210524182839/https://www.euroleague.net/news/i/8vdmgdeqhuswjqfm/laso-named-gomelskiy-euroleague-coach-of-the-year-for-second-time'
F4MVP_2017 = _ARCHIVE + '20201109035028/https://www.euroleague.net/final-four/belgrade-2018/news/i/8r3oqram9e8uuqvt/doncic-chosen-final-four-mvp'
TEAM1_2017 = _ARCHIVE + '20201124211937/https://www.euroleague.net/news/i/8q8jd3dq5w55m5ab/2017-18-all-euroleague-first-team-presented-by-7days'
TEAM2_2017 = _ARCHIVE + '20201124203812/https://www.euroleague.net/news/i/8qbb3a9iw6ykxips/2017-18-all-euroleague-second-team-presented-by-7days'
COACH_2018 = _ARCHIVE + '20201128190915/https://www.euroleague.net/news/i/9swxiqt8pkv49saj/coach-of-the-year-dimitris-itoudis-cska-moscow'
F4MVP_2018 = _ARCHIVE + '20210120200049/https://www.euroleague.net/final-four/vitoria-gasteiz-2019/news/i/9ocgp4v43o4a5w3t/final-four-mvp-will-clyburn-cska-moscow'
TEAM1_2018 = _ARCHIVE + '20210117043731/https://www.euroleague.net/news/i/9nhvy8y5s6sg8pkv/2018-19-all-euroleague-first-team-presented-by-7days'
TEAM2_2018 = _ARCHIVE + '20201130121702/https://www.euroleague.net/news/i/9nkkbiwf3w6gc5n9/2018-19-all-euroleague-second-team-presented-by-7days'
COACH_2020 = _EUROHOOPS + '1220874/efes-ergin-ataman-wins-euroleague-coach-of-the-year/'
F4MVP_2020 = _ARCHIVE + '20210531003504/https://www.euroleague.net/news/i/bk3mj9rkxlhk5aec/micic-is-chosen-final-four-mvp'
TEAM1_2020 = _EUROHOOPS + '1208511/edy-tavares-completes-all-euroleague-first-team/'
TEAM2_2020 = _EUROHOOPS + '1208573/clyburn-davies-de-colo-larkin-shields-make-all-euroleague-second-team/'
DEFENDER_2021 = _LEAGUE + 'kyle-hines-is-the-2021-22-euroleague-best-defender'
F4MVP_2021 = _LEAGUE + 'micic-repeats-as-final-four-mvp'
MVP_2021 = _LEAGUE + '2021-22-turkish-airlines-euroleague-mvp-nikola-mirotic-fc-barcelona'
RISING_2021 = _LEAGUE + 'barcelonas-rokas-jokubaitis-wins-the-rising-star-trophy'
SCORER_2021 = _LEAGUE + '2021-22-alphonso-ford-top-scorer-trophy-winner-vasilije-micic-anadolu-efes-istanbul'
TEAM1_2021 = _LEAGUE + 'meet-the-2021-22-all-euroleague-first-team'
TEAM2_2021 = _LEAGUE + 'this-is-the-2021-22-all-euroleague-second-team'
COACH_2022 = _LEAGUE + 'tae2223-coach-of-the-year-georgios-bartzokas-olympiacos-piraeus'
DEFENDER_2022 = _LEAGUE + 'walter-tavares-is-the-2022-23-euroleague-best-defender'
F4MVP_2022 = _LEAGUE + 'edy-tavares-crowned-as-final-four-mvp'
MVP_2022 = _LEAGUE + '2022-23-turkish-airlines-euroleague-mvp-sasha-vezenkov-olympiacos-piraeus'
RISING_2022 = _LEAGUE + 'yam-madar-is-the-2022-23-euroleague-rising-star-winner'
SCORER_2022 = _LEAGUE + 'sasha-vezenkov-captures-the-2022-23-ford-top-scorer-trophy'
TEAM1_2022 = _LEAGUE + 'the-all-euroleague-first-team-is-announced'
TEAM2_2022 = _LEAGUE + 'here-is-your-2022-23-all-euroleague-second-team'
COACH_2023 = _LEAGUE + 'chus-mateo-is-voted-by-his-peers-as-the-euroleague-coach-of-the-year'
DEFENDER_2023 = _LEAGUE + 'thomas-walkup-of-olympiacos-is-voted-the-2023-24-euroleague-best-defender'
F4MVP_2023 = _LEAGUE + 'kostas-sloukas-is-the-final-four-mvp'
MVP_2023 = _LEAGUE + '2023-24-turkish-airlines-euroleague-mvp-mike-james-as-monaco'
RISING_2023 = _LEAGUE + 'albas-gabriele-procida-secures-2023-24-euroleague-rising-star-award'
SCORER_2023 = _LEAGUE + 'baskonias-markus-howard-wins-the-2023-24-alphonso-ford-top-scorer-trophy'
TEAM1_2023 = _LEAGUE + 'meet-the-2023-24-all-euroleague-first-team'
TEAM2_2023 = _LEAGUE + 'meet-the-2023-24-all-euroleague-second-team'
COACH_2024 = _LEAGUE + 'sarunas-jasikevicius-named-2024-25-aleksander-gomelskiy-coach-of-the-year'
DEFENDER_2024 = _LEAGUE + 'nick-weiler-babb-is-named-the-2024-25-euroleague-best-defender'
F4MVP_2024 = _LEAGUE + 'final-four-mvp-nigel-hayes-davis-fenerbahce-beko-istanbul'
MVP_2024 = _LEAGUE + '202425-turkish-airlines-euroleague-mvp-kendrick-nunn-panathinaikos-aktor-athens'
RISING_2024 = _LEAGUE + 'pariss-nadir-hifi-is-the-2024-25-euroleague-rising-star'
SCORER_2024 = _LEAGUE + 'kendrick-nunn-is-the-2024-25-alphonso-ford-top-scorer-trophy-winner'
TEAM1_2024 = _LEAGUE + 'euroleague-basketball-names-the-202425-all-euroleague-first-team'
TEAM2_2024 = _LEAGUE + 'euroleague-basketball-announces-the-202425-all-euroleague-second-team'
COACH_2025 = _LEAGUE + 'pedro-martinez-honored-as-2025-26-alexander-gomelskiy-coach-of-the-year'
DEFENDER_2025 = _LEAGUE + 'alpha-diallo-crowned-euroleague-best-defender'
F4MVP_2025 = _LEAGUE + 'evan-fournier-takes-2026-final-four-mvp-honors'
MVP_2025 = _LEAGUE + 'sasha-vezenkov-is-the-2025-26-euroleague-mvp'
RISING_2025 = _LEAGUE + 'valencias-jean-montero-named-2025-26-euroleague-rising-star'
SCORER_2025 = _LEAGUE + 'sasha-vezenkov-is-the-2025-26-alphonso-ford-top-scorer-trophy-winner'
TEAM1_2025 = _LEAGUE + 'the-stars-of-the-season-your-2025-26-all-euroleague-first-team'
TEAM2_2025 = _LEAGUE + 'excellence-continued-the-2025-26-all-euroleague-second-team'

WINNERS = {
    2004: {
        'mvp': [('Anthony Parker', None, 'TEL', AWARDS_2004, True)],
        'f4mvp': [('Sarunas Jasikevicius', 'ADG', 'TEL', AWARDS_2004, True)],
        'first': [
            ('Sarunas Jasikevicius', 'ADG', 'TEL', AWARDS_2004, True),
            ('Arvydas Macijauskas', 'CBV', 'BAS', AWARDS_2004, True),
            ('Anthony Parker', None, 'TEL', AWARDS_2004, True),
            ('David Andersen', 'AKT', 'CSK', AWARDS_2004, True),
            ('Nikola Vujcic', 'APB', 'TEL', AWARDS_2004, True),
        ],
        'second': [
            ('Jaka Lakovic', 'ATA', 'PAN', AWARDS_2004, True),
            ('Marcus Brown', 'AHT', 'CSK', AWARDS_2004, True),
            ('Charles Smith', 'CTN', 'Scavolini Pesaro', AWARDS_2004, True),
            ('Luis Scola', 'AJG', 'BAS', AWARDS_2004, True),
            ('Tanoka Beard', 'BTR', 'ZAL', AWARDS_2004, True),
        ],
        'defender': [('Dimitris Diamantidis', 'JKO', 'PAN', AWARDS_2004, True)],
        'rising': [('Erazem Lorbek', 'BWL', 'Fortitudo Bologna', AWARDS_2004, True)],
        'scorer': [('Charles Smith', 'CTN', 'Scavolini Pesaro', AWARDS_2004, True)],
        'coach': [('Pini Gershon', 'CAA', 'TEL', AWARDS_2004, True)],
    },
    2005: {
        'mvp': [('Anthony Parker', None, 'TEL', TEAM1_2005, True)],
        'f4mvp': [('Theo Papaloukas', 'ATW', 'CSK', AWARDS_2005, True)],
        'first': [
            ('Theo Papaloukas', 'ATW', 'CSK', TEAM1_2005, True),
            ('Juan Carlos Navarro', 'ADI', 'BAR', TEAM1_2005, True),
            ('Anthony Parker', None, 'TEL', TEAM1_2005, True),
            ('Luis Scola', 'AJG', 'BAS', TEAM1_2005, True),
            ('Nikola Vujcic', 'APB', 'TEL', TEAM1_2005, True),
        ],
        'second': [
            ('Pablo Prigioni', 'CBX', 'BAS', TEAM1_2005, True),
            ('Vassilis Spanoulis', 'JUO', 'PAN', TEAM1_2005, True),
            ('Trajan Langdon', 'BEB', 'CSK', TEAM1_2005, True),
            ('Jorge Garbajosa', 'AHV', 'MAL', TEAM1_2005, True),
            ('Darjus Lavrinovic', 'BWK', 'ZAL', TEAM1_2005, True),
        ],
        'defender': [('Dimitris Diamantidis', 'JKO', 'PAN', TEAM1_2005, True)],
        'rising': [('Andrea Bargnani', 'BWZ', 'Benetton Treviso', TEAM1_2005, True)],
        'scorer': [('Drew Nicholas', 'KNG', 'Benetton Treviso', TEAM1_2005, True)],
        'coach': [('Ettore Messina', 'WAF', 'CSK', AWARDS_2005, True)],
    },
    2006: {
        'mvp': [('Theo Papaloukas', 'ATW', 'CSK', TEAM1_2006, True)],
        'f4mvp': [('Dimitris Diamantidis', 'JKO', 'PAN', AWARDS_2006, True)],
        'first': [
            ('Theo Papaloukas', 'ATW', 'CSK', TEAM1_2006, True),
            ('Dimitris Diamantidis', 'JKO', 'PAN', TEAM1_2006, True),
            ('Juan Carlos Navarro', 'ADI', 'BAR', TEAM1_2006, True),
            ('Trajan Langdon', 'BEB', 'CSK', TEAM1_2006, True),
            ('Luis Scola', 'AJG', 'BAS', TEAM1_2006, True),
            ('Nikola Vujcic', 'APB', 'TEL', TEAM1_2006, True),
        ],
        'second': [
            ('Pablo Prigioni', 'CBX', 'BAS', TEAM1_2006, True),
            ('Igor Rakocevic', 'ANB', 'BAS', TEAM1_2006, True),
            ('Ramunas Siskauskas', 'JMM', 'PAN', TEAM1_2006, True),
            ('Matjaz Smodis', 'ALC', 'CSK', TEAM1_2006, True),
            ('Lazaros Papadopoulos', 'APP', 'Dynamo Moscow', TEAM1_2006, True),
        ],
        'defender': [('Dimitris Diamantidis', 'JKO', 'PAN', TEAM1_2006, True)],
        'rising': [('Rudy Fernandez', 'BMT', 'JOV', TEAM1_2006, True)],
        'scorer': [('Igor Rakocevic', 'ANB', 'BAS', TEAM1_2006, True)],
        'coach': [('Zeljko Obradovic', 'WBC', 'PAN', AWARDS_2006, True)],
    },
    2007: {
        'mvp': [('Ramunas Siskauskas', 'JMM', 'CSK', TEAM1_2007, True)],
        'f4mvp': [('Trajan Langdon', 'BEB', 'CSK', AWARDS_2007, True)],
        'first': [
            ('Terrell McIntyre', 'KWI', 'SIE', TEAM1_2007, True),
            ('Trajan Langdon', 'BEB', 'CSK', TEAM1_2007, True),
            ('Ramunas Siskauskas', 'JMM', 'CSK', TEAM1_2007, True),
            ('Terence Morris', 'LTS', 'TEL', TEAM1_2007, True),
            ('Tiago Splitter', 'CBY', 'BAS', TEAM1_2007, True),
        ],
        'second': [
            ('Theo Papaloukas', 'ATW', 'CSK', TEAM1_2007, True),
            ('Bootsy Thornton', 'CCA', 'SIE', TEAM1_2007, True),
            ('Yotam Halperin', 'AOZ', 'TEL', TEAM1_2007, True),
            ('Ksystof Lavrinovic', 'BLH', 'SIE', TEAM1_2007, True),
            ('Nikola Pekovic', 'KNN', 'PAR', TEAM1_2007, True),
        ],
        'defender': [('Dimitris Diamantidis', 'JKO', 'PAN', AWARDS_2007, True)],
        'rising': [('Danilo Gallinari', 'KRD', 'MIL', AWARDS_2007, True)],
        'scorer': [('Marc Salyers', 'TEU', 'ROA', TEAM1_2007, True)],
        'coach': [('Ettore Messina', 'WAF', 'CSK', AWARDS_2007, True)],
    },
    2008: {
        'mvp': [('Juan Carlos Navarro', 'ADI', 'BAR', TEAM1_2008, True)],
        'f4mvp': [('Vassilis Spanoulis', 'JUO', 'PAN', F4MVP_2008, True)],
        'first': [
            ('Terrell McIntyre', 'KWI', 'SIE', TEAM1_2008, True),
            ('Juan Carlos Navarro', 'ADI', 'BAR', TEAM1_2008, True),
            ('Igor Rakocevic', 'ANB', 'BAS', TEAM1_2008, True),
            ('Ioannis Bourousis', 'AQU', 'OLY', TEAM1_2008, True),
            ('Nikola Pekovic', 'KNN', 'PAN', TEAM1_2008, True),
        ],
        'second': [
            ('Theo Papaloukas', 'ATW', 'OLY', TEAM1_2008, True),
            ('Vassilis Spanoulis', 'JUO', 'PAN', TEAM1_2008, True),
            ('Ramunas Siskauskas', 'JMM', 'CSK', TEAM1_2008, True),
            ('Erazem Lorbek', 'BWL', 'CSK', TEAM1_2008, True),
            ('Tiago Splitter', 'CBY', 'BAS', TEAM1_2008, True),
        ],
        'defender': [('Dimitris Diamantidis', 'JKO', 'PAN', AWARDS_2008, True)],
        'rising': [('Novica Velickovic', 'JNN', 'PAR', AWARDS_2008, True)],
        'scorer': [('Igor Rakocevic', 'ANB', 'BAS', AWARDS_2008, True)],
        'coach': [('Dusko Vujosevic', 'WBH', 'PAR', AWARDS_2008, True)],
    },
    2009: {
        'mvp': [('Milos Teodosic', 'JDR', 'OLY', TEAM1_2009, True)],
        'f4mvp': [('Juan Carlos Navarro', 'ADI', 'BAR', AWARDS_2009, True)],
        'first': [
            ('Milos Teodosic', 'JDR', 'OLY', TEAM1_2009, True),
            ('Juan Carlos Navarro', 'ADI', 'BAR', TEAM1_2009, True),
            ('Linas Kleiza', '001925', 'OLY', TEAM1_2009, True),
            ('Victor Khryapa', 'BCQ', 'CSK', TEAM1_2009, True),
            ('Aleks Maric', '001922', 'PAR', TEAM1_2009, True),
        ],
        'second': [
            ('Bo McCalebb', '002014', 'PAR', TEAM1_2009, True),
            ('Josh Childress', '001225', 'OLY', TEAM1_2009, True),
            ('Ramunas Siskauskas', 'JMM', 'CSK', TEAM1_2009, True),
            ('Erazem Lorbek', 'BWL', 'BAR', TEAM1_2009, True),
            ('Tiago Splitter', 'CBY', 'BAS', TEAM1_2009, True),
        ],
        'defender': [('Victor Khryapa', 'BCQ', 'CSK', AWARDS_2009, True)],
        'rising': [('Ricky Rubio', 'LFW', 'BAR', AWARDS_2009, True)],
        'scorer': [('Linas Kleiza', '001925', 'OLY', AWARDS_2009, True)],
        'coach': [('Xavi Pascual', 'KOW', 'BAR', AWARDS_2009, True)],
    },
    2010: {
        'mvp': [('Dimitris Diamantidis', 'JKO', 'PAN', TEAM1_2010, True)],
        'f4mvp': [('Dimitris Diamantidis', 'JKO', 'PAN', AWARDS_2010, True)],
        'first': [
            ('Dimitris Diamantidis', 'JKO', 'PAN', TEAM1_2010, True),
            ('Juan Carlos Navarro', 'ADI', 'BAR', TEAM1_2010, True),
            ('Fernando San Emeterio', '000518', 'BAS', TEAM1_2010, True),
            ('Mike Batiste', 'AJV', 'PAN', TEAM1_2010, True),
            ('Sofoklis Schortsanitis', 'JXX', 'TEL', TEAM1_2010, True),
        ],
        'second': [
            ('Jeremy Pargo', '002834', 'TEL', TEAM1_2010, True),
            ('Vassilis Spanoulis', 'JUO', 'OLY', TEAM1_2010, True),
            ('Sergio Llull', 'TGB', 'MAD', TEAM1_2010, True),
            ('Dusko Savanovic', 'KOD', 'PAM', TEAM1_2010, True),
            ('Ksystof Lavrinovic', 'BLH', 'SIE', TEAM1_2010, True),
        ],
        'defender': [('Dimitris Diamantidis', 'JKO', 'PAN', AWARDS_2010, True)],
        'rising': [('Nikola Mirotic', '000796', 'MAD', AWARDS_2010, True)],
        'scorer': [('Igor Rakocevic', 'ANB', 'IST', AWARDS_2010, True)],
        'coach': [('Zeljko Obradovic', 'WBC', 'PAN', AWARDS_2010, True)],
    },
    2011: {
        'mvp': [('Andrei Kirilenko', '003530', 'CSK', TEAM1_2011, True)],
        'f4mvp': [('Vassilis Spanoulis', 'JUO', 'OLY', AWARDS_2011, True)],
        'first': [
            ('Dimitris Diamantidis', 'JKO', 'PAN', TEAM1_2011, True),
            ('Vassilis Spanoulis', 'JUO', 'OLY', TEAM1_2011, True),
            ('Andrei Kirilenko', '003530', 'CSK', TEAM1_2011, True),
            ('Erazem Lorbek', 'BWL', 'BAR', TEAM1_2011, True),
            ('Nenad Krstic', 'AUO', 'CSK', TEAM1_2011, True),
        ],
        'second': [
            ('Milos Teodosic', 'JDR', 'CSK', TEAM1_2011, True),
            ('Bo McCalebb', '002014', 'SIE', TEAM1_2011, True),
            ('Juan Carlos Navarro', 'ADI', 'BAR', TEAM1_2011, True),
            ('Henry Domercant', 'JIS', 'UNK', TEAM1_2011, True),
            ('Mike Batiste', 'AJV', 'PAN', TEAM1_2011, True),
        ],
        'defender': [('Andrei Kirilenko', '003530', 'CSK', AWARDS_2011, True)],
        'rising': [('Nikola Mirotic', '000796', 'MAD', AWARDS_2011, True)],
        'scorer': [('Bo McCalebb', '002014', 'SIE', AWARDS_2011, True)],
        'coach': [('Dusan Ivkovic', 'WAG', 'OLY', AWARDS_2011, True)],
    },
    2012: {
        'mvp': [('Vassilis Spanoulis', 'JUO', 'OLY', AWARDS_2012, True)],
        'f4mvp': [('Vassilis Spanoulis', 'JUO', 'OLY', AWARDS_2012, True)],
        'first': [
            ('Dimitris Diamantidis', 'JKO', 'PAN', TEAM1_2012, True),
            ('Vassilis Spanoulis', 'JUO', 'OLY', TEAM1_2012, True),
            ('Rudy Fernandez', 'BMT', 'MAD', TEAM1_2012, True),
            ('Nenad Krstic', 'AUO', 'CSK', TEAM1_2012, True),
            ('Ante Tomic', '002507', 'BAR', TEAM1_2012, True),
        ],
        'second': [
            ('Milos Teodosic', 'JDR', 'CSK', TEAM1_2012, True),
            ('Juan Carlos Navarro', 'ADI', 'BAR', TEAM1_2012, True),
            ('Victor Khryapa', 'BCQ', 'CSK', TEAM1_2012, True),
            ('Nikola Mirotic', '000796', 'MAD', TEAM1_2012, True),
            ('Shawn James', '001335', 'TEL', TEAM1_2012, True),
        ],
        'defender': [('Stephane Lasme', '001287', 'PAN', AWARDS_2012, True)],
        'rising': [('Kostas Papanikolaou', '001255', 'OLY', AWARDS_2012, True)],
        'scorer': [('Bobby Brown', '000129', 'SIE', AWARDS_2012, True)],
        'coach': [('Georgios Bartzokas', '001869', 'OLY', AWARDS_2012, True)],
    },
    2013: {
        'mvp': [('Sergio Rodriguez', 'CVM', 'MAD', AWARDS_2013, True)],
        'f4mvp': [('Tyrese Rice', '003367', 'TEL', AWARDS_2013, True)],
        'first': [
            ('Sergio Rodriguez', 'CVM', 'MAD', TEAM1_2013, True),
            ('Keith Langford', '001887', 'MIL', TEAM1_2013, True),
            ('Rudy Fernandez', 'BMT', 'MAD', TEAM1_2013, True),
            ('Sonny Weems', '003443', 'CSK', TEAM1_2013, True),
            ('Ante Tomic', '002507', 'BAR', TEAM1_2013, True),
        ],
        'second': [
            ('Vassilis Spanoulis', 'JUO', 'OLY', TEAM1_2013, True),
            ('Ricky Hickman', '004159', 'TEL', TEAM1_2013, True),
            ('Victor Khryapa', 'BCQ', 'CSK', TEAM1_2013, True),
            ('Nikola Mirotic', '000796', 'MAD', TEAM1_2013, True),
            ('Stephane Lasme', '001287', 'PAN', TEAM1_2013, True),
        ],
        'defender': [('Bryant Dunston', '003048', 'OLY', AWARDS_2013, True)],
        'rising': [('Bogdan Bogdanovic', '002821', 'PAR', AWARDS_2013, True)],
        'scorer': [('Keith Langford', '001887', 'MIL', AWARDS_2013, True)],
        'coach': [('David Blatt', 'WBB', 'TEL', AWARDS_2013, True)],
    },
    2014: {
        'mvp': [('Nemanja Bjelica', '001413', 'ULK', AWARDS_2014, True)],
        'f4mvp': [('Andres Nocioni', 'APR', 'MAD', AWARDS_2014, True)],
        'first': [
            ('Milos Teodosic', 'JDR', 'CSK', TEAM1_2014, True),
            ('Vassilis Spanoulis', 'JUO', 'OLY', TEAM1_2014, True),
            ('Nemanja Bjelica', '001413', 'ULK', TEAM1_2014, True),
            ('Felipe Reyes', 'AAX', 'MAD', TEAM1_2014, True),
            ('Boban Marjanovic', 'LMG', 'RED', TEAM1_2014, True),
        ],
        'second': [
            ('Nando de Colo', '002100', 'CSK', TEAM1_2014, True),
            ('Andrew Goudelock', '004903', 'ULK', TEAM1_2014, True),
            ('Rudy Fernandez', 'BMT', 'MAD', TEAM1_2014, True),
            ('Devin Smith', '001274', 'TEL', TEAM1_2014, True),
            ('Ante Tomic', '002507', 'BAR', TEAM1_2014, True),
        ],
        'defender': [('Bryant Dunston', '003048', 'OLY', AWARDS_2014, True)],
        'rising': [('Bogdan Bogdanovic', '002821', 'ULK', AWARDS_2014, True)],
        'scorer': [('Taylor Rochestie', '002972', 'NOV', AWARDS_2014, True)],
        'coach': [('Pablo Laso', 'BSS', 'MAD', AWARDS_2014, True)],
    },
    2015: {
        'mvp': [('Nando de Colo', '002100', 'CSK', MVP_2023, True)],
        'f4mvp': [('Nando de Colo', '002100', 'CSK', F4MVP_2015, True)],
        'first': [
            ('Milos Teodosic', 'JDR', 'CSK', TEAM1_2015, True),
            ('Malcolm Delaney', '004331', 'TIV', TEAM1_2015, True),
            ('Nando de Colo', '002100', 'CSK', TEAM1_2015, True),
            ('Jan Vesely', '000925', 'ULK', TEAM1_2015, True),
            ('Ioannis Bourousis', 'AQU', 'BAS', TEAM1_2015, True),
        ],
        'second': [
            ('Luigi Datome', 'CCD', 'ULK', TEAM1_2015, True),
            ('Quincy Miller', '006657', 'RED', TEAM1_2015, True),
            ('Anthony Randolph', '005757', 'TIV', TEAM1_2015, True),
            ('Ekpe Udoh', '006503', 'ULK', TEAM1_2015, True),
            ('Gustavo Ayon', '005927', 'MAD', TEAM1_2015, True),
        ],
        'defender': [('Kyle Hines', '002812', 'CSK', DEFENDER_2015, True)],
        'rising': [('Alex Abrines', '003478', 'BAR', RISING_2024, True)],
        'scorer': [('Nando de Colo', '002100', 'CSK', SCORER_2023, True)],
        'coach': [('Dimitrios Itoudis', 'CAG', 'CSK', COACH_2015, True)],
    },
    2016: {
        'mvp': [('Sergio Llull', 'TGB', 'MAD', MVP_2023, True)],
        'f4mvp': [('Ekpe Udoh', '006503', 'ULK', F4MVP_2016, True)],
        'first': [
            ('Sergio Llull', 'TGB', 'MAD', TEAM1_2016, True),
            ('Nando de Colo', '002100', 'CSK', TEAM1_2016, True),
            ('Bogdan Bogdanovic', '002821', 'ULK', TEAM1_2016, True),
            ('Georgios Printezis', 'AMM', 'OLY', TEAM1_2016, True),
            ('Ekpe Udoh', '006503', 'ULK', TEAM1_2016, True),
        ],
        'second': [
            ('Milos Teodosic', 'JDR', 'CSK', TEAM1_2016, True),
            ('Brad Wanamaker', '005838', 'DAR', TEAM1_2016, True),
            ('Nicolo Melli', '002849', 'BAM', TEAM1_2016, True),
            ('Bryant Dunston', '003048', 'IST', TEAM1_2016, True),
            ('Gustavo Ayon', '005927', 'MAD', TEAM1_2016, True),
        ],
        'defender': [('Adam Hanga', '005099', 'BAS', DEFENDER_2023, True)],
        'rising': [('Luka Doncic', '005929', 'MAD', RISING_2024, True)],
        'scorer': [('Keith Langford', '001887', 'UNK', SCORER_2023, True)],
        'coach': [('Zeljko Obradovic', 'WBC', 'ULK', COACH_2016, True)],
    },
    2017: {
        'mvp': [('Luka Doncic', '005929', 'MAD', MVP_2023, True)],
        'f4mvp': [('Luka Doncic', '005929', 'MAD', F4MVP_2017, True)],
        'first': [
            ('Nick Calathes', '001932', 'PAN', TEAM1_2017, True),
            ('Nando de Colo', '002100', 'CSK', TEAM1_2017, True),
            ('Luka Doncic', '005929', 'MAD', TEAM1_2017, True),
            ('Tornike Shengelia', '001133', 'BAS', TEAM1_2017, True),
            ('Jan Vesely', '000925', 'ULK', TEAM1_2017, True),
        ],
        'second': [
            ('Kevin Pangos', '006433', 'ZAL', TEAM2_2017, True),
            ('Sergio Rodriguez', 'CVM', 'CSK', TEAM2_2017, True),
            ('Vassilis Spanoulis', 'JUO', 'OLY', TEAM2_2017, True),
            ('Alexey Shved', 'KVZ', 'KHI', TEAM2_2017, True),
            ('Paulius Jankunas', 'BWI', 'ZAL', TEAM2_2017, True),
        ],
        'defender': [('Kyle Hines', '002812', 'CSK', DEFENDER_2023, True)],
        'rising': [('Luka Doncic', '005929', 'MAD', RISING_2024, True)],
        'scorer': [('Alexey Shved', 'KVZ', 'KHI', SCORER_2023, True)],
        'coach': [('Pablo Laso', 'BSS', 'MAD', COACH_2017, True)],
    },
    2018: {
        'mvp': [('Jan Vesely', '000925', 'ULK', MVP_2023, True)],
        'f4mvp': [('Will Clyburn', '004888', 'CSK', F4MVP_2018, True)],
        'first': [
            ('Nick Calathes', '001932', 'PAN', TEAM1_2018, True),
            ('Kostas Sloukas', '001926', 'ULK', TEAM1_2018, True),
            ('Will Clyburn', '004888', 'CSK', TEAM1_2018, True),
            ('Brandon Davies', '007870', 'ZAL', TEAM1_2018, True),
            ('Jan Vesely', '000925', 'ULK', TEAM1_2018, True),
        ],
        'second': [
            ('Nando de Colo', '002100', 'CSK', TEAM2_2018, True),
            ('Mike James', '005985', 'MIL', TEAM2_2018, True),
            ('Vasilije Micic', '002580', 'IST', TEAM2_2018, True),
            ('Vincent Poirier', '004887', 'BAS', TEAM2_2018, True),
            ('Edy Tavares', '005791', 'MAD', TEAM2_2018, True),
        ],
        'defender': [('Edy Tavares', '005791', 'MAD', DEFENDER_2023, True)],
        'rising': [('Goga Bitadze', '006809', 'BUD', RISING_2024, True)],
        'scorer': [('Mike James', '005985', 'MIL', SCORER_2023, True)],
        'coach': [('Dimitrios Itoudis', 'CAG', 'CSK', COACH_2018, True)],
    },
    2020: {
        'mvp': [('Vasilije Micic', '002580', 'IST', MVP_2023, True)],
        'f4mvp': [('Vasilije Micic', '002580', 'IST', F4MVP_2020, True)],
        'first': [
            ('Kevin Pangos', '006433', 'DYR', TEAM1_2020, True),
            ('Vasilije Micic', '002580', 'IST', TEAM1_2020, True),
            ('Vladimir Lucic', '001288', 'MUN', TEAM1_2020, True),
            ('Nikola Mirotic', '000796', 'BAR', TEAM1_2020, True),
            ('Edy Tavares', '005791', 'MAD', TEAM1_2020, True),
        ],
        'second': [
            ('Shane Larkin', '007200', 'IST', TEAM2_2020, True),
            ('Nando De Colo', '002100', 'ULK', TEAM2_2020, True),
            ('Will Clyburn', '004888', 'CSK', TEAM2_2020, True),
            ('Shavon Shields', '007831', 'MIL', TEAM2_2020, True),
            ('Brandon Davies', '007870', 'BAR', TEAM2_2020, True),
        ],
        'defender': [('Edy Tavares', '005791', 'MAD', DEFENDER_2023, True)],
        'rising': [('Usman Garuba', '007630', 'MAD', RISING_2024, True)],
        'scorer': [('Alexey Shved', 'KVZ', 'KHI', SCORER_2023, True)],
        'coach': [('Ergin Ataman', 'WCL', 'IST', COACH_2020, True)],
    },
    2021: {
        'mvp': [('Nikola Mirotic', '000796', 'BAR', MVP_2021, True)],
        'f4mvp': [('Vasilije Micic', '002580', 'IST', F4MVP_2021, True)],
        'first': [
            ('Mike James', '005985', 'MCO', TEAM1_2021, True),
            ('Shane Larkin', '007200', 'IST', TEAM1_2021, True),
            ('Sasha Vezenkov', '003469', 'OLY', TEAM1_2021, True),
            ('Nikola Mirotic', '000796', 'BAR', TEAM1_2021, True),
            ('Edy Tavares', '005791', 'MAD', TEAM1_2021, True),
        ],
        'second': [
            ('Kostas Sloukas', '001926', 'OLY', TEAM2_2021, True),
            ('Vasilije Micic', '002580', 'IST', TEAM2_2021, True),
            ('Vladimir Lucic', '001288', 'MUN', TEAM2_2021, True),
            ('Shavon Shields', '007831', 'MIL', TEAM2_2021, True),
            ('Georgios Papagiannis', '005844', 'PAN', TEAM2_2021, True),
        ],
        'defender': [('Kyle Hines', '002812', 'MIL', DEFENDER_2021, True)],
        'rising': [('Rokas Jokubaitis', '007519', 'BAR', RISING_2021, True)],
        'scorer': [('Vasilije Micic', '002580', 'IST', SCORER_2021, True)],
        'coach': [('Georgios Bartzokas', '001869', 'OLY', COACH_2022, True)],
    },
    2022: {
        'mvp': [('Sasha Vezenkov', '003469', 'OLY', MVP_2022, True)],
        'f4mvp': [('Edy Tavares', '005791', 'MAD', F4MVP_2022, True)],
        'first': [
            ('Lorenzo Brown', '009622', 'TEL', TEAM1_2022, True),
            ('Dzanan Musa', '006540', 'MAD', TEAM1_2022, True),
            ('Sasha Vezenkov', '003469', 'OLY', TEAM1_2022, True),
            ('Mathias Lessort', '003842', 'PAR', TEAM1_2022, True),
            ('Edy Tavares', '005791', 'MAD', TEAM1_2022, True),
        ],
        'second': [
            ('Mike James', '005985', 'MCO', TEAM2_2022, True),
            ('Darius Thompson', '011078', 'BAS', TEAM2_2022, True),
            ('Wade Baldwin IV', '009863', 'TEL', TEAM2_2022, True),
            ('Kevin Punter', '009862', 'PAR', TEAM2_2022, True),
            ('Nikola Mirotic', '000796', 'BAR', TEAM2_2022, True),
        ],
        'defender': [('Edy Tavares', '005791', 'MAD', DEFENDER_2022, True)],
        'rising': [('Yam Madar', '011052', 'PAR', RISING_2022, True)],
        'scorer': [('Sasha Vezenkov', '003469', 'OLY', SCORER_2022, True)],
        'coach': [('Georgios Bartzokas', '001869', 'OLY', COACH_2022, True)],
    },
    2023: {
        'mvp': [('Mike James', '005985', 'MCO', MVP_2023, True)],
        'f4mvp': [('Kostas Sloukas', '001926', 'PAN', F4MVP_2023, True)],
        'first': [
            ('Facundo Campazzo', '005928', 'MAD', TEAM1_2023, True),
            ('Mike James', '005985', 'MCO', TEAM1_2023, True),
            ('Kendrick Nunn', '012774', 'PAN', TEAM1_2023, True),
            ('Nigel Hayes-Davis', '008962', 'ULK', TEAM1_2023, True),
            ('Mathias Lessort', '003842', 'PAN', TEAM1_2023, True),
        ],
        'second': [
            ('Lorenzo Brown', '009622', 'TEL', TEAM2_2023, True),
            ('Kostas Sloukas', '001926', 'PAN', TEAM2_2023, True),
            ('Wade Baldwin IV', '009863', 'TEL', TEAM2_2023, True),
            ('Mario Hezonja', '003108', 'MAD', TEAM2_2023, True),
            ('Edy Tavares', '005791', 'MAD', TEAM2_2023, True),
        ],
        'defender': [('Thomas Walkup', '008855', 'OLY', DEFENDER_2023, True)],
        'rising': [('Gabriele Procida', '008384', 'BER', RISING_2023, True)],
        'scorer': [('Markus Howard', '011948', 'BAS', SCORER_2023, True)],
        'coach': [('Chus Mateo', 'DAS', 'MAD', COACH_2023, True)],
    },
    2024: {
        'mvp': [('Kendrick Nunn', '012774', 'PAN', MVP_2024, True)],
        'f4mvp': [('Nigel Hayes-Davis', '008962', 'ULK', F4MVP_2024, True)],
        'first': [
            ('T.J. Shorts', '012608', 'PRS', TEAM1_2024, True),
            ('Carsen Edwards', '011987', 'MUN', TEAM1_2024, True),
            ('Kendrick Nunn', '012774', 'PAN', TEAM1_2024, True),
            ('Sasha Vezenkov', '003469', 'OLY', TEAM1_2024, True),
            ('Nigel Hayes-Davis', '008962', 'ULK', TEAM1_2024, True),
        ],
        'second': [
            ('Mike James', '005985', 'MCO', TEAM2_2024, True),
            ('Theo Maledon', '007027', 'ASV', TEAM2_2024, True),
            ('Evan Fournier', '013380', 'OLY', TEAM2_2024, True),
            ('Juancho Hernangomez', '012712', 'PAN', TEAM2_2024, True),
            ('Edy Tavares', '005791', 'MAD', TEAM2_2024, True),
        ],
        'defender': [('Nick Weiler-Babb', '010391', 'MUN', DEFENDER_2024, True)],
        'rising': [('Nadir Hifi', '012640', 'PRS', RISING_2024, True)],
        'scorer': [('Kendrick Nunn', '012774', 'PAN', SCORER_2024, True)],
        'coach': [('Sarunas Jasikevicius', 'ADG', 'ULK', COACH_2024, True)],
    },
    2025: {
        'mvp': [('Sasha Vezenkov', '003469', 'OLY', MVP_2025, True)],
        'f4mvp': [('Evan Fournier', '013380', 'OLY', F4MVP_2025, True)],
        'first': [
            ('Sylvain Francisco', '007975', 'ZAL', TEAM1_2025, True),
            ('Jean Montero', '010042', 'PAM', TEAM1_2025, True),
            ('Elijah Bryant', '009846', 'HTA', TEAM1_2025, True),
            ('Sasha Vezenkov', '003469', 'OLY', TEAM1_2025, True),
            ('Nikola Milutinov', '003941', 'OLY', TEAM1_2025, True),
        ],
        'second': [
            ('Wade Baldwin IV', '009863', 'ULK', TEAM2_2025, True),
            ('Tyler Dorsey', '009849', 'OLY', TEAM2_2025, True),
            ('Kendrick Nunn', '012774', 'PAN', TEAM2_2025, True),
            ('Talen Horton-Tucker', '014124', 'ULK', TEAM2_2025, True),
            ('Edy Tavares', '005791', 'MAD', TEAM2_2025, True),
        ],
        'defender': [('Alpha Diallo', '011226', 'MCO', DEFENDER_2025, True)],
        'rising': [('Jean Montero', '010042', 'PAM', RISING_2025, True)],
        'scorer': [('Sasha Vezenkov', '003469', 'OLY', SCORER_2025, True)],
        'coach': [('Pedro Martinez', 'CWX', 'PAM', COACH_2025, True)],
    },
}
