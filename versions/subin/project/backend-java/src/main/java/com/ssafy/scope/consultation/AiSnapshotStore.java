package com.ssafy.scope.consultation;
import com.ssafy.scope.draft.DraftHash;
import java.nio.file.*;
import java.nio.channels.FileChannel;
import java.nio.ByteBuffer;
import java.nio.file.attribute.PosixFilePermissions;
import java.io.IOException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.*;
@Component
public class AiSnapshotStore {
    private final Path root;
    private final DraftHash hashes;
    public AiSnapshotStore(@Value("${app.ai.snapshot-directory:../storage/ai-requests}")String directory,DraftHash hashes){this.root=Path.of(directory).toAbsolutePath().normalize();this.hashes=hashes;}
    public String write(String requestId,byte[] bytes){return write(requestId,bytes,"CONSULT");}
    public String write(String requestId,byte[] bytes,String task){
        if(!java.util.Set.of("CONSULT","RECOMMEND","COMPARE","CHANGE","REVIEW_GUIDE").contains(task))throw new IllegalArgumentException("Unsupported snapshot task");
        if(!TransactionSynchronizationManager.isActualTransactionActive())throw new IllegalStateException("Snapshot requires transaction");
        if(!requestId.matches("[a-f0-9-]{36}"))throw new IllegalArgumentException("Server-generated request ID required");
        String key=task.toLowerCase(java.util.Locale.ROOT)+"/"+requestId+".json";Path path=root.resolve(key);boolean created=false;
        try{
            Files.createDirectories(path.getParent());privateMode(root,true);privateMode(path.getParent(),true);
            try(var out=FileChannel.open(path,StandardOpenOption.CREATE_NEW,StandardOpenOption.WRITE)){
                created=true;privateMode(path,false);var buffer=ByteBuffer.wrap(bytes);while(buffer.hasRemaining())out.write(buffer);out.force(true);
            }
        }catch(IOException ex){try{if(created)Files.deleteIfExists(path);}catch(IOException ignored){}throw new IllegalStateException("Snapshot storage unavailable");}
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization(){@Override public void afterCompletion(int status){if(status!=STATUS_COMMITTED)try{Files.deleteIfExists(path);}catch(IOException ignored){}}});
        return key;
    }
    public byte[] read(String key,String hash){
        if(key==null||!key.matches("(consult|recommend|compare|change|review_guide)/[a-f0-9-]{36}\\.json"))throw new IllegalStateException("Invalid snapshot key");
        Path path=root.resolve(key).normalize();
        try{
            if(Files.isSymbolicLink(path)||!path.toRealPath().startsWith(root.toRealPath())||Files.size(path)>262144)throw new IOException();
            byte[] bytes=Files.readAllBytes(path);
            if(!hashes.shaBytes(bytes).equals(hash))throw new IOException();return bytes;
        }catch(IOException ex){throw new IllegalStateException("Snapshot missing or corrupted");}
    }
    private void privateMode(Path path,boolean directory)throws IOException{
        try{Files.setPosixFilePermissions(path,PosixFilePermissions.fromString(directory?"rwx------":"rw-------"));}catch(UnsupportedOperationException ignored){}
    }
}
