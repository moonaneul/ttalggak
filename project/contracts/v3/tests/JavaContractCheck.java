import com.ssafy.scope.contractv3.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import tools.jackson.databind.json.JsonMapper;
public class JavaContractCheck{
 public static void main(String[] args)throws Exception{
  var dir=Path.of(args[0]);var mapper=JsonMapper.builder().build();String[] tasks={"CONSULT","RECOMMEND","COMPARE","CHANGE","REVIEW_GUIDE"};
  for(String task:tasks){byte[] raw=Files.readAllBytes(dir.resolve("examples/"+task+"_wire.json"));
   if(!JavaAiClient.sha256(raw).equals(Files.readString(dir.resolve("examples/"+task+"_wire.sha256")).trim()))throw new AssertionError("Wire bytes mismatch");
   String name=switch(task){case "CONSULT"->"ConsultRequest";case "RECOMMEND"->"RecommendRequest";case "COMPARE"->"CompareRequest";case "CHANGE"->"ChangeRequest";default->"ReviewRequest";};
   var cls=Class.forName("com.ssafy.scope.contractv3.AiDtos$"+name);var obj=mapper.readValue(raw,cls);
   Files.write(dir.resolve("verification_java_"+task+".json"),mapper.writeValueAsBytes(obj));
   var responseClass=Class.forName("com.ssafy.scope.contractv3.AiDtos$"+switch(task){case "CONSULT"->"ConsultOK";case "RECOMMEND"->"RecommendOK";case "COMPARE"->"CompareOK";case "CHANGE"->"ChangeOK";default->"ReviewOK";});
   var response=mapper.readValue(Files.readAllBytes(dir.resolve("examples/"+task+"_response.json")),responseClass);
   Files.write(dir.resolve("verification_java_response_"+task+".json"),mapper.writeValueAsBytes(response));
  }
  String s="한🙂글";if(!JavaAiClient.codePointSlice(s,1,2).equals("🙂"))throw new AssertionError("Unicode offsets");
  System.out.println("PASS: five Java DTO round-trips, exact UTF-8 hashes, Unicode code-point offsets");
 }
}
