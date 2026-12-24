#include "voice_rack_test.h"
#include <iostream>
int main(){bool ok=vita_mod::voiceRackTest();std::cout<<"Unified rack layout: "<<(ok?"passed":"failed")<<'\n';return ok?0:1;}
