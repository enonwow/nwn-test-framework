// ft_badreq: fault case bad_requests. A click line written by hand with no request behind it (the runner must FAIL
// input_unserved and missing_click_frame: a bot cannot fake an input it never asked for), and a shot and a click whose
// names would become paths (refused in the bot: FAIL shot_valid / click_valid, nothing shot or queued).
#include "lib_selftest"

void main()
{
    SetLocalString(GetModule(), "ST_PREFIX", "FAULT");
    StLog("click 7 ghost at 10,10");
    StShot("../outside");
    StClick(10, 10, "a b");
    DelayCommand(2.0, StDone());
}
