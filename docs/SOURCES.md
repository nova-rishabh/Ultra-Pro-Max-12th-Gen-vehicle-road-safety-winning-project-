# Sources

Every number we quote, with where it came from. Press reports are marked; check the primary document before a number goes in the deck. Credits for code and data are at the end.

## Road deaths
- Over-speeding linked to 68.1% of road deaths in 2023: MoRTH, reported by PTI. [Add the exact PTI link and the MoRTH report.]
- Two-wheeler riders 46.2% of road deaths; rural areas 70.8%: event page, coers.iitm.ac.in/road-safety-hackathon-2027 (check the year it states).
- 70.8% of road deaths in 2024 in rural areas: MoRTH, Road Accidents in India 2024, Table 7.1 (cited in the idea presentation, p.1).
- Road traffic deaths in India, 2021: 153,972 reported; WHO estimate 216,618 (95% CI 193,271 to 239,965): WHO India country profile, 2023 (cited in the idea presentation, p.9).

## V2V in India
- Draft amendment to the Central Motor Vehicles Rules issued by MoRTH on 3 Aug 2026, 30 days for comments. Two stages: from 1 Oct 2027 for vehicles fitted with V2V (standard AIS-230); from 1 Oct 2028 for all new L, M and N category vehicles. Band 5.875 to 5.925 GHz. Press: businesstoday.in (3 Aug 2026); business-standard.com (3 Aug 2026). Industry response: 5gaa.org (26 Aug 2026). No final notification found as of 14 Dec 2026.
- Not evidence: the 8 Jan 2026 statement that V2V could cut accidents by 80% (indiatvnews.com) is a minister's claim, not a study.

## FASTag
- FASTag-only toll lanes from 15/16 Feb 2021; M and N category vehicles (four wheels or more); G.S.R. 690(E), 6 Nov 2020. Press: autocarindia.com (Feb 2021); morth.gov.in legislation page.
- 11.86 crore issued, about 5.9 crore active, Dec 2025: Rajya Sabha reply, via business-standard.com.
- Barrier-free tolling reading FASTag and plates on moving traffic: Choryasi plaza, NH-48, Gujarat, from 1 May 2026 (businesstoday.in).
- Toll-timestamp speeding fine, Mumbai-Pune Expressway, 2020: business-standard.com (20 Jul 2020).
- Hyderabad considering deducting challans from FASTag balance: trak.in (30 Aug 2026).

## Existing systems (prior art)
- TiHAN V2X testbed, IIT Hyderabad: tihan.iith.ac.in.
- Roads that Honk, Jammu-Srinagar highway (HP Lubricants): digit.in; team-bhp.com.
- IIT Mandi blind-turn warning system (2021): dailypioneer.com.
- Speed feedback signs, downstream effect: NHTSA DOT HS 813 170 (rosap.ntl.bts.gov); University of Wisconsin TOPS Lab (2012).
- Variable speed limits, Delhi-Meerut Expressway pilot from 15 Aug 2026: businesstoday.in (6 Aug 2026).
- Wrong-way detection: Connecticut DOT (2026, 300th system); Massachusetts DOT.
- Vehicles carrying roadside sensor data: Virginia Tech, symbiotic highway sensor network (2005).

## Added 15 Dec (prior-art check, see PRIOR_ART.md)
- V2V benefit scales with the square of the equipped share (20% gives 4%): US DOT, Connected Vehicle Deployment Decision Support, Summary Report, Mar 2020 (transportation.gov).
- Speed-sign "sign effectiveness" chart: All Traffic Solutions StreetSmart reporting guide (Dec 2022, via townsend.delaware.gov). Unverified.
- Drivers brake at a radar pédagogique and re-accelerate after it: French Senate report r16-644 (2016), citing a parliamentary question.
- Average-speed camera cost about £40,000 to £45,000 per fixed camera: Oxfordshire County Council paper, Sep 2021.
- E-ZPass suspensions for repeat speeders in MD, NY, PA: Washington Times, 20 Dec 2014.
- Warnings before fines by post: Minneapolis (minneapolismn.gov), Los Angeles (laist.com).
- LoRa traffic-flow detection: Asiain and Antolin, Sensors 21(2):338, 2021. Virginia DOT VTRC 21-R24, 2021.
- Roads that Honk, Jammu-Srinagar NH1: drivespark.com, 26 Apr 2017.
- Curves, potholes and steep grades 14.47% of accidents in 2023 (press, via Vikaspedia); MoRTH Road Accidents in India 2023, Table 3.5 to be read.

## Tools and credits
- SUMO, Eclipse Foundation, EPL-2.0: sumo.dlr.de.
- OpenStreetMap data, ODbL, © OpenStreetMap contributors: both road shapes (exported 15 Dec 2026) and the road search, using Geofabrik's northern India extract (download.geofabrik.de).
- Terrain Tiles on AWS (Mapzen/Tilezen, registry.opendata.aws/terrain-tiles): ground heights used to choose the curve. Not used in the simulation.
- pydeck 0.9.4, Apache 2.0: the dashboard map. Background map © CARTO, © OpenStreetMap contributors.
- OpenCV (opencv-python 5.1.0.95), Apache 2.0. Streamlit, Apache 2.0.
- Versions below are the ones we tested on Python 3.11 (licences from each package's metadata).
- SUMO 1.29.0 via `eclipse-sumo`, `libsumo` and `traci` (pip), EPL-2.0 or GPL-2.0-or-later: simulation and its Python control interface (eclipse.dev/sumo).
- Streamlit 1.68.0, Apache 2.0: the dashboard (streamlit.io).
- Altair 6.4.0 (installed with Streamlit), BSD 3-Clause: the dashboard charts (altair-viz.github.io).
- Overpass font, SIL Open Font License 1.1, from Google Fonts: the dashboard and the phone demo (overpassfont.org). Descended from the US highway sign alphabet.
- pandas 3.1.2, BSD 3-Clause: tables in the dashboard (pandas.pydata.org).
- NumPy 2.4.6, BSD 3-Clause: random numbers and maths in the simulation (numpy.org).
- Matplotlib 3.11.2, Matplotlib licence (PSF-based): experiment charts in `results/` (matplotlib.org).
- pytest 9.2.0, MIT: tests (pytest.org).
