#pragma once
#include "Secure.h"
#include "Identity.h"
#include <psa/crypto.h>
#include <nvs.h>
namespace secure {
class CounterDB {
 nvs_handle_t h{};
 public:
 bool open(){return nvs_open("vl3",NVS_READWRITE,&h)==ESP_OK;}
 bool read(uint32_t id,uint32_t &v){
  char key[12];snprintf(key,sizeof key,"k%08lx",(unsigned long)id);
  auto e=nvs_get_u32(h,key,&v);
  if(e==ESP_ERR_NVS_NOT_FOUND){v=0;return true;}
  return e==ESP_OK;
 }
 bool write(uint32_t id,uint32_t v){
  char key[12];snprintf(key,sizeof key,"k%08lx",(unsigned long)id);
  return nvs_set_u32(h,key,v)==ESP_OK&&nvs_commit(h)==ESP_OK;
 }
};
constexpr psa_algorithm_t algorithm=PSA_ALG_ECDSA(PSA_ALG_SHA_256);
inline bool signFrame(uint8_t* p){
 if(!ownId||!groupId)return false;
 psa_key_attributes_t a=PSA_KEY_ATTRIBUTES_INIT;
 psa_set_key_usage_flags(&a,PSA_KEY_USAGE_SIGN_MESSAGE);
 psa_set_key_type(&a,PSA_KEY_TYPE_ECC_KEY_PAIR(PSA_ECC_FAMILY_SECP_R1));
 psa_set_key_algorithm(&a,algorithm);psa_set_key_bits(&a,256);
 mbedtls_svc_key_id_t key{};size_t n=0;
 auto status=psa_import_key(&a,ownSecret,32,&key);psa_reset_key_attributes(&a);
 if(status!=PSA_SUCCESS)return false;
 status=psa_sign_message(key,algorithm,p,BODY,p+BODY,64,&n);
 psa_destroy_key(key);return status==PSA_SUCCESS&&n==64;
}
inline bool verify(const uint8_t* pub,const uint8_t* p){
 psa_key_attributes_t a=PSA_KEY_ATTRIBUTES_INIT;
 psa_set_key_usage_flags(&a,PSA_KEY_USAGE_VERIFY_MESSAGE);
 psa_set_key_type(&a,PSA_KEY_TYPE_ECC_PUBLIC_KEY(PSA_ECC_FAMILY_SECP_R1));
 psa_set_key_algorithm(&a,algorithm);psa_set_key_bits(&a,256);
 mbedtls_svc_key_id_t key{};
 auto s=psa_import_key(&a,pub,65,&key);psa_reset_key_attributes(&a);
 if(s!=PSA_SUCCESS)return false;
 s=psa_verify_message(key,algorithm,p,BODY,p+BODY,64);
 psa_destroy_key(key);return s==PSA_SUCCESS;
}
static CounterDB db;
static Gate gate;
static bool ready=false;
static uint32_t nextCounter=0;
inline bool start(){
 if(!ownId||!groupId||psa_crypto_init()!=PSA_SUCCESS||!db.open()||
    !db.read(ownId,nextCounter)||!gate.begin(db,peers,peerCount))return false;
 uint8_t check[N]={};memcpy(check,"LOCAL-CHECK",11);
 for(size_t j=0;j<peerCount;j++)if(peers[j].id==ownId)
  return ready=peers[j].role==ownRole&&signFrame(check)&&verify(peers[j].key,check);
 return false;
}
inline bool make(uint8_t* out,uint8_t kind,const Pose& pose){
 if(!ready||nextCounter==UINT32_MAX||
   (ownRole==CAR&&(kind<1||kind>3))||(ownRole==SIGN&&kind!=4))return false;
 uint32_t ctr=nextCounter+1;
 if(!db.write(ownId,ctr)){ready=false;return false;}
 nextCounter=ctr;frame(out,groupId,ownId,ctr,kind,pose,sharePosition);
 return signFrame(out);
}
inline const char* receive(const uint8_t* p,int n,bool lora,uint32_t at,uint32_t now,const Pose& self){
 if(!ready)return "unprovisioned";
 return gate.ingest(db,verify,peers,peerCount,groupId,ownId,p,n,lora,at,now,self);
}
}
