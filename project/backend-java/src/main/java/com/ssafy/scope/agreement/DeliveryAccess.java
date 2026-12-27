package com.ssafy.scope.agreement;
import java.util.Set;import com.ssafy.scope.auth.MemberMapper;import com.ssafy.scope.common.*;import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;
@Service @Profile("db")
public class DeliveryAccess {
 private final ChangeAccess access;private final AgreementService agreements;private final MemberMapper members;private final DeliveryMapper rows;
 public DeliveryAccess(ChangeAccess access,AgreementService agreements,MemberMapper members,DeliveryMapper rows){this.access=access;this.agreements=agreements;this.members=members;this.rows=rows;}
 ContractDraftService.Locked lock(long workspace,String side,boolean write){return access.lock(workspace,side,write);}
 ContractDraftService.Locked lockExistingWork(long workspace,String side){
  // The participant and source rows are locked even when a new trade is not required.
  return access.lock(workspace,side,false);
 }
 ContractDraftService.Locked worker(long space,long owner){return access.worker(space,owner);}
 AgreementDtos.Confirmed current(ContractDraftService.Locked l,long revision){
  return current(l,revision,false);
 }
 AgreementDtos.Confirmed currentForExistingWork(ContractDraftService.Locked l,long revision){
  return current(l,revision,true);
 }
 private AgreementDtos.Confirmed current(ContractDraftService.Locked l,long revision,boolean allowRestricted){
  if(!Set.of("DEVELOPING","REVIEWING","REVIEW_ACCEPTED","CLOSED_NORMAL").contains(l.space().phase()))throw stale();
  for(long id:new long[]{l.basis().clientId(),l.basis().developerId()}){
   var member=members.findPublic(id);
   if(member==null||!member.canContinueExistingTrade()||(!allowRestricted&&!"ACTIVE".equals(member.status())))throw stale();
  }
  var agreement=agreements.confirmed(l);
  if(!agreement.revisionId().equals(Long.toString(revision)))throw stale();
  return agreement;
 }
 DeliveryMapper.Row delivery(long id){var d=rows.find(id);if(d==null)throw ApiException.hidden();return d;}
 DeliveryMapper.Inspection inspection(long id){var i=rows.inspection(id);if(i==null)throw ApiException.hidden();return i;}
 boolean deliveryCurrentForExistingWork(ContractDraftService.Locked l,DeliveryMapper.Row d){
  return deliveryCurrent(l,d,true);
 }
 private boolean deliveryCurrent(ContractDraftService.Locked l,DeliveryMapper.Row d,boolean allowRestricted){
  try{
   current(l,d.revisionId(),allowRestricted);
   if(d.status().equals("DRAFT")){
    var latest=rows.latest(l.space().id());
    return l.space().phase().equals("DEVELOPING")&&latest!=null&&latest.id()==d.id();
   }
   return java.util.Objects.equals(rows.current(l.space().id()),d.id());
  }catch(ApiException ex){return false;}
 }
 boolean inspectionCurrent(ContractDraftService.Locked l,DeliveryMapper.Inspection i){
  return inspectionCurrent(l,i,false);
 }
 boolean inspectionCurrentForExistingWork(ContractDraftService.Locked l,DeliveryMapper.Inspection i){
  return inspectionCurrent(l,i,true);
 }
 private boolean inspectionCurrent(ContractDraftService.Locked l,DeliveryMapper.Inspection i,boolean allowRestricted){
  return i.workspaceId()==l.space().id()&&deliveryCurrent(l,delivery(i.deliveryId()),allowRestricted);
 }
 void open(ContractDraftService.Locked l,DeliveryMapper.Inspection i,long version,long epoch){
  open(l,i,version,epoch,false);
 }
 void openForExistingWork(ContractDraftService.Locked l,DeliveryMapper.Inspection i,long version,long epoch){
  open(l,i,version,epoch,true);
 }
 private void open(ContractDraftService.Locked l,DeliveryMapper.Inspection i,long version,long epoch,boolean allowRestricted){
  VersionGuard.matches(l.space().stateEpoch(),epoch);
  VersionGuard.matches(i.rowVersion(),version);
  if(!l.space().phase().equals("REVIEWING")||!i.status().equals("OPEN")||!inspectionCurrent(l,i,allowRestricted))throw stale();
 }
 static ApiException stale(){return new ApiException(409,"STALE_REVISION","확정 계약·납품본·검수 기준이 변경되었습니다. 최신 내용을 확인해 주세요.");}
}
