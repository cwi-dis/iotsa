#include <Esp.h>
#include "iotsaFS.h"
#include "iotsaFilesUpload.h"

#ifdef IOTSA_HAS_WEBSERVER
void IotsaFilesUploadMod::setup() {
}

static File _uploadFile;
static String _uploadPath;
static bool _uploadOK;

void
IotsaFilesUploadMod::uploadHandler() {
  HTTPUpload& upload = app.server->upload();
  _uploadOK = false;
  if(upload.status == UPLOAD_FILE_START){
    _uploadPath = "/data/" + upload.filename;
    IOTSA_LOG("iotsaFilesUpload", "uploading %s", _uploadPath.c_str());
    if(IOTSA_FS.exists(_uploadPath)) IOTSA_FS.remove(_uploadPath);
#ifndef IOTSA_FS_OPEN_2_ARGS
    _uploadFile = IOTSA_FS.open(_uploadPath, "w", true);
#else
    _uploadFile = IOTSA_FS.open(_uploadPath, "w");
#endif
    //DBG_OUTPUT_PORT.print("Upload: START, filename: "); DBG_OUTPUT_PORT.println(upload.filename);
  } else if(upload.status == UPLOAD_FILE_WRITE){
    if(_uploadFile) _uploadFile.write(upload.buf, upload.currentSize);
    //DBG_OUTPUT_PORT.print("Upload: WRITE, Bytes: "); DBG_OUTPUT_PORT.println(upload.currentSize);
  } else if(upload.status == UPLOAD_FILE_END){
    if(_uploadFile) {
        _uploadFile.close();
        _uploadOK = true;
    }
    //DBG_OUTPUT_PORT.print("Upload: END, Size: "); DBG_OUTPUT_PORT.println(upload.totalSize);
  } else if(upload.status == UPLOAD_FILE_ABORTED){
    // The client went away. Don't keep the file open, or keep half a file
    IOTSA_LOG("iotsaFilesUpload", "upload of %s aborted", _uploadPath.c_str());
    if(_uploadFile) {
        _uploadFile.close();
        IOTSA_FS.remove(_uploadPath);
    }
  }
}

void
IotsaFilesUploadMod::uploadOkHandler() {
  String message;
  if (_uploadOK) {
    IOTSA_LOG_DEBUG("iotsaFilesUpload", "upload ok");
    app.server->send(200, "text/plain", "OK");
  } else {
    IOTSA_LOG("iotsaFilesUpload", "upload failed");
    app.server->send(403, "text/plain", "FAIL");
  }
}

#ifdef IOTSA_WITH_WEB
void IotsaFilesUploadMod::uploadFormHandler() {
  String message = "<form method='POST' action='/upload' enctype='multipart/form-data'>Select file to upload:<input type='file' name='blob'><br>Filename:<input name='filename'><br><input type='submit' value='Update'></form>";
  app.server->send(200, "text/html", message);
}
#endif // IOTSA_WITH_WEB

void IotsaFilesUploadMod::lateSetup() {
  addWebHandler("/upload", std::bind(&IotsaFilesUploadMod::uploadOkHandler, this), std::bind(&IotsaFilesUploadMod::uploadHandler, this), "uploadfiles");
#ifdef IOTSA_WITH_WEB
  addWebHandler("/upload", std::bind(&IotsaFilesUploadMod::uploadFormHandler, this), "uploadfiles", true);
#endif
  name = "filesupload";
}

#ifdef IOTSA_WITH_WEB
String IotsaFilesUploadMod::info() {
  return "<p>See <a href=\"/upload\">/upload</a> for uploading new files.</p>";
}
#endif // IOTSA_WITH_WEB

void IotsaFilesUploadMod::loop() {

}
#endif // IOTSA_HAS_WEBSERVER
