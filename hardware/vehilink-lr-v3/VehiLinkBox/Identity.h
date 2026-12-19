#pragma once
#include "Secure.h"
// Fail closed until tools/provision.py generates a unique identity per box.
namespace secure {
constexpr uint32_t ownId=0,groupId=0;
constexpr uint8_t ownRole=CAR;
constexpr bool sharePosition=false;
static const uint8_t ownSecret[32]={};
static const Peer peers[1]={};
constexpr size_t peerCount=0;
}
