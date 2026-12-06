// ft_noshot: fault case missing_shot. A shot line written by hand without its pixel code;
// the runner postcheck must FAIL missing_shots.
#include "lib_selftest"

void main()
{
    SetLocalString(GetModule(), "ST_PREFIX", "FAULT");
    StLog("shot planted_no_frame code 5");
    StCheck("planted_pass", TRUE);
    DelayCommand(2.0, StDone());
}
