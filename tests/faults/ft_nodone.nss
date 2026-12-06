// ft_nodone: fault case no_done. A passing check, but the bot never calls StDone: the runner must FAIL runner_done.
#include "lib_selftest"

void main()
{
    SetLocalString(GetModule(), "ST_PREFIX", "FAULT");
    StCheck("planted_pass", TRUE);
    StSummary();
}
