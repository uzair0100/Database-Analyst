"""Common English words and words used in data questions.

Why: the corrector must never "fix" an ordinary word into a database value.
"""

COMMON_WORDS = set("""
a about above after again against all almost alone along already also although always am
among an and another any anyone anything are area around as ask at away back be became
because become been before began behind being below best better between big both but by
call came can cannot case certain change clear come could day did differ do does done down
during each early eight either end enough even ever every everyone everything fact far few
find first five for form found four from full further gave general get give go going good
got great group had half has have having he head help her here high him his how however i
if important in into is it its just keep kind knew know large last late later least left
less let like likely line little long look made make man many may me mean might more most
mostly move much must my near need never new next nine no not nothing now number of off
often old on once one only open or order other our out over own part past people per
perhaps place point possible present put quite rather real really right room said same saw
say second see seem seen set seven several shall she should show side since six small so
some someone something sometimes still such sure take tell ten than that the their them
then there these they thing think this those though three through thus time to today
together too took toward turn two under until up upon us use used very want was way we
week well went were what whatever when where whether which while who whole whose why will
with within without word work would year yes yet you young your

account active actual added amount analysis annual answer average balance bar based billing
bottom brand budget business buy bought bill category chart city client code column company
compare comparison cost count country current customer daily data database date december
decrease delete deleted delivered delivery detail difference distinct distribution drop
earliest employee entry expensive february figure filter fifth fourth growth gross half
highest history hour income increase item january july june latest limit list listed
location lowest march margin market maximum median method minimum minute monday month
monthly name net november october office overall paid payment percent percentage period
popular price product profit purchase quantity quarter quarterly rank ranking rate rating
ratio record region report result return revenue review row sale sales saturday score
september seller sent shipped shipping sold sort sorted spend spent staff state status
stock store sum summary sunday supplier table target tax third thursday top total track
trend tuesday type unit update user value versus volume wednesday week weekend weekly
worst yearly april august friday
""".split())
