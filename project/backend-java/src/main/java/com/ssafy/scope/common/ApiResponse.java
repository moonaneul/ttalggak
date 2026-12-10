package com.ssafy.scope.common;
import jakarta.servlet.http.HttpServletRequest;
public record ApiResponse<T>(T data, Meta meta) {
 public record Meta(String requestId) {}
 public static <T> ApiResponse<T> of(T value,HttpServletRequest request){return new ApiResponse<>(value,new Meta(RequestIdFilter.id(request)));}
}
