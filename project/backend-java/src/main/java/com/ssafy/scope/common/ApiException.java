package com.ssafy.scope.common;
public class ApiException extends RuntimeException {
 public final int status;
 public final String code;
 public ApiException(int status,String code,String message){super(message);this.status=status;this.code=code;}
 public static ApiException unauthorized(){return new ApiException(401,"AUTHENTICATION_REQUIRED","로그인이 필요합니다.");}
 public static ApiException hidden(){return new ApiException(404,"RESOURCE_NOT_FOUND","자료를 찾을 수 없습니다.");}
}
