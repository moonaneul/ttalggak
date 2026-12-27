package com.ssafy.scope.common;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.dao.DataAccessException;
import org.springframework.security.access.AccessDeniedException;
import org.slf4j.LoggerFactory;
import java.util.List;
@RestControllerAdvice
public class ApiExceptionHandler {
 private ResponseEntity<ApiErrors.Envelope> result(HttpServletRequest r,int status,String code,String message,List<ApiErrors.Detail> details){return ResponseEntity.status(status).body(ApiErrors.body(r,code,message,details));}
 @ExceptionHandler(ApiException.class) ResponseEntity<ApiErrors.Envelope> api(ApiException e,HttpServletRequest r){return result(r,e.status,e.code,e.getMessage(),List.of());}
 @ExceptionHandler(MethodArgumentNotValidException.class) ResponseEntity<ApiErrors.Envelope> invalid(MethodArgumentNotValidException e,HttpServletRequest r){return result(r,400,"VALIDATION_FAILED","입력값을 확인해 주세요.",e.getBindingResult().getFieldErrors().stream().map(f->new ApiErrors.Detail(f.getField(),f.getDefaultMessage())).toList());}
 @ExceptionHandler({HttpMessageNotReadableException.class,MethodArgumentTypeMismatchException.class}) ResponseEntity<ApiErrors.Envelope> format(Exception e,HttpServletRequest r){return result(r,400,"VALIDATION_FAILED","요청 형식을 확인해 주세요.",List.of());}
 @ExceptionHandler({org.springframework.web.servlet.resource.NoResourceFoundException.class,org.springframework.web.servlet.NoHandlerFoundException.class}) ResponseEntity<ApiErrors.Envelope> missing(Exception e,HttpServletRequest r){return result(r,404,"RESOURCE_NOT_FOUND","자료를 찾을 수 없습니다.",List.of());}
 @ExceptionHandler(org.springframework.web.HttpRequestMethodNotSupportedException.class) ResponseEntity<ApiErrors.Envelope> method(Exception e,HttpServletRequest r){return result(r,405,"METHOD_NOT_ALLOWED","지원하지 않는 요청 방식입니다.",List.of());}
 @ExceptionHandler(org.springframework.web.multipart.MaxUploadSizeExceededException.class) ResponseEntity<ApiErrors.Envelope> oversized(Exception e,HttpServletRequest r){return result(r,413,"DOCUMENT_TOO_LARGE","파일은 최대 10MiB까지 첨부할 수 있습니다.",List.of());}
 @ExceptionHandler(org.springframework.web.multipart.MultipartException.class) ResponseEntity<ApiErrors.Envelope> multipart(org.springframework.web.multipart.MultipartException e,HttpServletRequest r){return result(r,400,"VALIDATION_FAILED","첨부 요청 형식을 확인해 주세요.",List.of());}
 @ExceptionHandler(org.springframework.web.multipart.support.MissingServletRequestPartException.class) ResponseEntity<ApiErrors.Envelope> missingPart(Exception e,HttpServletRequest r){return result(r,400,"VALIDATION_FAILED","첨부 파일을 선택해 주세요.",List.of());}
 @ExceptionHandler(org.springframework.web.HttpMediaTypeNotSupportedException.class) ResponseEntity<ApiErrors.Envelope> media(Exception e,HttpServletRequest r){return result(r,415,"UNSUPPORTED_MEDIA_TYPE","이 요청에서 지원하는 데이터 형식을 확인해 주세요.",List.of());}
 @ExceptionHandler(AccessDeniedException.class) ResponseEntity<ApiErrors.Envelope> denied(Exception e,HttpServletRequest r){return result(r,403,"ACTION_NOT_ALLOWED","이 작업을 할 수 없습니다.",List.of());}
 @ExceptionHandler(DataAccessException.class) ResponseEntity<ApiErrors.Envelope> db(Exception e,HttpServletRequest r){return result(r,503,"DATABASE_UNAVAILABLE","잠시 후 다시 시도해 주세요.",List.of());}
 @ExceptionHandler(Exception.class) ResponseEntity<ApiErrors.Envelope> other(Exception e,HttpServletRequest r){
  LoggerFactory.getLogger(getClass()).error("Request failed requestId={} type={}",RequestIdFilter.id(r),e.getClass().getSimpleName());
  return result(r,500,"INTERNAL_ERROR","요청을 처리하지 못했습니다.",List.of());
 }
}
