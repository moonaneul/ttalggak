package com.ssafy.scope.auth;
import com.ssafy.scope.workspace.WorkspaceMapper;
import com.ssafy.scope.common.ApiException;
import org.junit.jupiter.api.*;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
class AccessPolicyTest {
 MemberMapper members;WorkspaceMapper spaces;AccessPolicy access;
 void actor(String type,String status){var a=new SessionActor(10,1,type);SecurityContextHolder.getContext().setAuthentication(UsernamePasswordAuthenticationToken.authenticated(a,null,List.of()));when(members.findPublic(10)).thenReturn(new Member(10,"owner","owner",null,type,status,1));}
 @BeforeEach void setup(){members=mock(MemberMapper.class);spaces=mock(WorkspaceMapper.class);access=new AccessPolicy(members,spaces);}
 @AfterEach void clear(){SecurityContextHolder.clearContext();}
 @Test void restrictedAccountCanContinueExistingWorkButCannotStartNewTrade(){actor("USER","RESTRICTED");when(spaces.findForMember(1,10)).thenReturn(new WorkspaceMapper.Row(1,"DEVELOPING",2L,null,3,"CLIENT"));assertEquals("CLIENT",access.requireWorkspace(1,null).side());assertEquals(403,assertThrows(ApiException.class,access::requireNewTrade).status);}
 @Test void clientCannotUseDeveloperActionAndUnknownSpaceIsHidden(){actor("USER","ACTIVE");when(spaces.findForMember(1,10)).thenReturn(new WorkspaceMapper.Row(1,"DEVELOPING",2L,null,3,"CLIENT"));assertEquals(403,assertThrows(ApiException.class,()->access.requireWorkspace(1,"DEVELOPER")).status);assertEquals(404,assertThrows(ApiException.class,()->access.requireWorkspace(2,null)).status);assertDoesNotThrow(access::requireNewTrade);}
 @Test void adminDoesNotInheritParticipantOrNewTradePowers(){actor("ADMIN","ACTIVE");assertEquals(404,assertThrows(ApiException.class,()->access.requireWorkspace(1,null)).status);verifyNoInteractions(spaces);assertEquals(403,assertThrows(ApiException.class,access::requireNewTrade).status);}
 @Test void reportAdministrationRequiresAnActiveAdminInTheCurrentSession(){
  actor("USER","ACTIVE");assertEquals(403,assertThrows(ApiException.class,()->access.requireAdmin(false)).status);
  actor("ADMIN","RESTRICTED");assertEquals(403,assertThrows(ApiException.class,()->access.requireAdmin(false)).status);
  actor("ADMIN","ACTIVE");assertEquals(10,access.requireAdmin(false).id());
  when(members.lock(10)).thenReturn(new Member(10,"owner","owner",null,"ADMIN","ACTIVE",2));
  assertEquals(401,assertThrows(ApiException.class,()->access.requireAdmin(true)).status);
  verifyNoInteractions(spaces);
 }
 @Test void revokedAuthVersionAndLockedAccountFailClosed(){actor("USER","LOCKED");assertEquals(401,assertThrows(ApiException.class,access::requireNewTrade).status);actor("USER","ACTIVE");when(members.findPublic(10)).thenReturn(new Member(10,"owner","owner",null,"USER","ACTIVE",2));assertEquals(401,assertThrows(ApiException.class,access::requireNewTrade).status);}
}
