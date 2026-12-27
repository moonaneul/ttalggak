package com.ssafy.scope.common;
import jakarta.servlet.http.*;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;
import java.io.IOException;
import java.util.List;
@Component
public class ApiErrors {
 public record Detail(String field,String message){}
 public record Error(String code,String message,List<Detail> details){}
 public record Envelope(Error error,ApiResponse.Meta meta){}
 private final JsonMapper mapper;
 public ApiErrors(JsonMapper mapper){this.mapper=mapper;}
 public static Envelope body(HttpServletRequest req,String code,String message,List<Detail> details){return new Envelope(new Error(code,message,details),new ApiResponse.Meta(RequestIdFilter.id(req)));}
 public void write(HttpServletRequest req,HttpServletResponse res,int status,String code,String message)throws IOException{
  res.setStatus(status);res.setCharacterEncoding("UTF-8");res.setContentType("application/json");
  res.getWriter().write(mapper.writeValueAsString(body(req,code,message,List.of())));
 }
}
