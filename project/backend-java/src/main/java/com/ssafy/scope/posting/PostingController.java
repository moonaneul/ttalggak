package com.ssafy.scope.posting;
import com.ssafy.scope.common.ApiResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.context.annotation.Profile;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import static com.ssafy.scope.posting.PostingDtos.*;
@RestController @Profile("db") @RequestMapping("/api/v1")
public class PostingController {
    private final PostingService service;
    public PostingController(PostingService service){this.service=service;}
    @PostMapping("/postings") public ResponseEntity<ApiResponse<Detail>> publish(@Valid @RequestBody Publish input,@RequestHeader(value="Idempotency-Key",required=false)String key,HttpServletRequest r){var result=service.publish(input,key);return ResponseEntity.status(201).header(HttpHeaders.LOCATION,"/api/v1/postings/"+result.postingId()).body(ApiResponse.of(result,r));}
    @GetMapping("/postings") public ApiResponse<Page> search(@RequestParam(required=false)String q,@RequestParam(required=false)String cursor,@RequestParam(defaultValue="20")int limit,@RequestParam(defaultValue="OPEN")String status,@RequestParam(defaultValue="LATEST")String sort,HttpServletRequest r){return ApiResponse.of(service.search(q,cursor,limit,status,sort),r);}
    @GetMapping("/postings/{postingId}") public ApiResponse<Detail> get(@PathVariable long postingId,HttpServletRequest r){return ApiResponse.of(service.publicView(postingId),r);}
    @GetMapping("/members/me/postings") public ApiResponse<Page> mine(@RequestParam(required=false)Long cursor,@RequestParam(defaultValue="20")int limit,HttpServletRequest r){return ApiResponse.of(service.mine(cursor,limit),r);}
}
