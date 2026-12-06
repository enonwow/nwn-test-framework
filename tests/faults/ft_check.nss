// ft_check: fault case check_fails. One planted false check; the result must be FAIL.
#include "lib_selftest"

void main()
{
    SetLocalString(GetModule(), "ST_PREFIX", "FAULT");
    StCheck("planted_false", FALSE, "this check is false on purpose");
    DelayCommand(1.0, StDone());
}
