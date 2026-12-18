package com.ssafy.scope.auth;
public record Member(long id,String loginId,String nickname,String passwordHash,String accountType,String status,long authVersion) {
 public boolean canContinueExistingTrade(){return "USER".equals(accountType) && ("ACTIVE".equals(status) || "RESTRICTED".equals(status));}
 @Override public String toString(){return "Member[id="+id+"]";}
}
