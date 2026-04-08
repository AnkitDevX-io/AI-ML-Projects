import cloudinary
import cloudinary.uploader
import config
import os
from datetime import datetime

# ===================== CLOUDINARY CONFIG =====================
cloudinary.config(
    cloud_name=config.CLOUDINARY["cloud_name"],
    api_key=config.CLOUDINARY["api_key"],
    api_secret=config.CLOUDINARY["api_secret"],
    secure=True
)

# ===================== UPLOAD FUNCTION =====================

def upload_video(path, camera_id=None, event_type=None, delete_local=True):
    """
    Uploads a video clip to Cloudinary.
    
    Args:
        path: Local file path to upload
        camera_id: Camera identifier for organizing uploads
        event_type: Type of event (fight, accident, etc.)
        delete_local: Whether to delete local file after successful upload
    
    Returns:
        dict with 'url', 'public_id', 'success' keys
    """
    try:
        print(f"☁️ Uploading video to Cloudinary: {path} ...")
        
        # Create a descriptive public_id using camera and event info
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.basename(path)
        
        # Build folder structure: ai_surveillance/CAMERA_ID/EVENT_TYPE/
        folder_path = "ai_surveillance"
        if camera_id:
            folder_path += f"/{camera_id}"
        if event_type:
            folder_path += f"/{event_type}"
        
        # Upload with metadata
        result = cloudinary.uploader.upload(
            file=path,
            resource_type="video",
            folder=folder_path,
            overwrite=False,
            unique_filename=True,
            format="mp4",  # Force MP4 format
            eager=[
                {"format": "mp4", "transformation": [{"quality": "auto"}]}
            ],
            eager_async=True,
            context=f"camera={camera_id}|event={event_type}|timestamp={timestamp}"
        )

        video_url = result.get("secure_url")
        public_id = result.get("public_id")
        duration = result.get("duration", 0)
        size = result.get("bytes", 0)

        if video_url:
            print(f"✅ Cloud Upload Success!")
            print(f"   URL: {video_url}")
            print(f"   Public ID: {public_id}")
            print(f"   Duration: {duration}s | Size: {size/1024:.2f} KB")
            
            # Delete local file if requested and upload was successful
            if delete_local and config.DELETE_LOCAL_AFTER_UPLOAD:
                try:
                    os.remove(path)
                    print(f"🗑️ Local file deleted: {path}")
                except Exception as e:
                    print(f"⚠️ Could not delete local file: {e}")
            
            return {
                'success': True,
                'url': video_url,
                'public_id': public_id,
                'duration': duration,
                'size': size
            }
        else:
            print("⚠️ Upload succeeded but URL missing.")
            return {'success': False, 'url': None, 'public_id': None}

    except Exception as e:
        print(f"❌ Cloud Upload Failed: {e}")
        return {'success': False, 'url': None, 'public_id': None, 'error': str(e)}


def upload_image(path, camera_id=None, event_type=None, delete_local=True):
    """
    Upload image/snapshot to Cloudinary.
    Similar to upload_video but for images.
    """
    try:
        print(f"☁️ Uploading image to Cloudinary: {path} ...")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        folder_path = "ai_surveillance/snapshots"
        if camera_id:
            folder_path += f"/{camera_id}"
        
        result = cloudinary.uploader.upload(
            file=path,
            resource_type="image",
            folder=folder_path,
            overwrite=False,
            unique_filename=True
        )

        image_url = result.get("secure_url")
        public_id = result.get("public_id")

        if image_url:
            print(f"✅ Image Upload Success! URL → {image_url}")
            
            if delete_local and config.DELETE_LOCAL_AFTER_UPLOAD:
                try:
                    os.remove(path)
                    print(f"🗑️ Local file deleted: {path}")
                except:
                    pass
            
            return {'success': True, 'url': image_url, 'public_id': public_id}
        else:
            return {'success': False, 'url': None}

    except Exception as e:
        print(f"❌ Image Upload Failed: {e}")
        return {'success': False, 'url': None, 'error': str(e)}


def delete_from_cloudinary(public_id, resource_type="video"):
    """
    Delete a resource from Cloudinary by public_id.
    Useful when deleting events from database.
    """
    try:
        result = cloudinary.uploader.destroy(public_id, resource_type=resource_type)
        if result.get('result') == 'ok':
            print(f"☁️ Deleted from Cloudinary: {public_id}")
            return True
        else:
            print(f"⚠️ Could not delete from Cloudinary: {result}")
            return False
    except Exception as e:
        print(f"❌ Error deleting from Cloudinary: {e}")
        return False


def get_cloudinary_stats():
    """Get usage statistics from Cloudinary (optional)."""
    try:
        result = cloudinary.api.usage()
        return {
            'resources': result.get('resources', 0),
            'bandwidth': result.get('bandwidth', {}).get('usage', 0),
            'storage': result.get('storage', {}).get('usage', 0),
            'transformations': result.get('transformations', {}).get('usage', 0)
        }
    except Exception as e:
        print(f"⚠️ Could not fetch Cloudinary stats: {e}")
        return None