// cap_ev: the one event script of the capability suite; records what happened as module locals.
// Set at run time (cap_main, cap_world) on: module OnNuiEvent, OnPlayerGuiEvent, OnPlayerChat,
// placeable OnUsed, creature OnConversation. The bots read the locals back; nothing else reacts.
//   CAP_EV        last NUI event "<type>:<element>" of window capwin, CAP_EV_IDX its array index
//   CAP_GUI_<t>   count of GUIEVENT type t;  CAP_GUI_<t>_<n>  count of type t with integer n
//   CAP_CHAT      last chat message of the player
//   CAP_WEV_<e>   count of EVENT_SCRIPT_* e (placeable used, creature conversation)
#include "nw_inc_nui"

void Count(string sKey)
{
    SetLocalInt(GetModule(), sKey, GetLocalInt(GetModule(), sKey) + 1);
}

void main()
{
    object oMod = GetModule();
    int nEv = GetCurrentlyRunningEvent();
    if(nEv == EVENT_SCRIPT_MODULE_ON_NUI_EVENT)
    {
        if(NuiGetWindowId(NuiGetEventPlayer(), NuiGetEventWindow()) != "capwin") return;
        if(GetStringLeft(NuiGetEventType(), 5) == "mouse") return;   // mouseup follows click and would hide it
        SetLocalString(oMod, "CAP_EV", NuiGetEventType() + ":" + NuiGetEventElement());
        SetLocalInt(oMod, "CAP_EV_IDX", NuiGetEventArrayIndex());
        Count("CAP_EV_N");
    }
    else if(nEv == EVENT_SCRIPT_MODULE_ON_PLAYER_GUIEVENT)
    {
        string sT = IntToString(GetLastGuiEventType());
        Count("CAP_GUI_" + sT);
        Count("CAP_GUI_" + sT + "_" + IntToString(GetLastGuiEventInteger()));
    }
    else if(nEv == EVENT_SCRIPT_MODULE_ON_PLAYER_CHAT)
        SetLocalString(oMod, "CAP_CHAT", GetPCChatMessage());
    else
        Count("CAP_WEV_" + IntToString(nEv));
}
