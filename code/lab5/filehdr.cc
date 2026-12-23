// filehdr.cc 
//	Routines for managing the disk file header (in UNIX, this
//	would be called the i-node).
//
//	The file header is used to locate where on disk the 
//	file's data is stored.  We implement this as a fixed size
//	table of pointers -- each entry in the table points to the 
//	disk sector containing that portion of the file data
//	(in other words, there are no indirect or doubly indirect 
//	blocks). The table size is chosen so that the file header
//	will be just big enough to fit in one disk sector, 
//
//      Unlike in a real system, we do not keep track of file permissions, 
//	ownership, last modification date, etc., in the file header. 
//
//	A file header can be initialized in two ways:
//	   for a new file, by modifying the in-memory data structure
//	     to point to the newly allocated data blocks
//	   for a file already on disk, by reading the file header from disk
//
// Copyright (c) 1992-1993 The Regents of the University of California.
// All rights reserved.  See copyright.h for copyright notice and limitation 
// of liability and disclaimer of warranty provisions.

#include "copyright.h"

#include "system.h"
#include "filehdr.h"
#include <time.h>

static_assert(sizeof(FileHeader) == SectorSize, "file header must fit one sector");

FileHeader::FileHeader()
{
    numBytes = 0;
    modifiedTime = 0;
    memset(dataSectors, 0, sizeof(dataSectors));
    indirectSector = -1;
}

//----------------------------------------------------------------------
// FileHeader::Allocate
// 	Initialize a fresh file header for a newly created file.
//	Allocate data blocks for the file out of the map of free disk blocks.
//	Return FALSE if there are not enough free blocks to accomodate
//	the new file.
//
//	"freeMap" is the bit map of free disk sectors
//	"fileSize" is the bit map of free disk sectors
//----------------------------------------------------------------------

bool
FileHeader::Allocate(BitMap *freeMap, int fileSize)
{ 
    if (fileSize < 0 || fileSize > MaxFileSize) return FALSE;
    int numSectors = divRoundUp(fileSize, SectorSize);
    if (freeMap->NumClear() < numSectors + (numSectors > NumDirect ? 1 : 0))
	return FALSE;		// not enough space

    modifiedTime = (int)time(NULL);
    return Extend(freeMap, fileSize);
}

bool
FileHeader::Extend(BitMap *freeMap, int fileSize)
{
    if (fileSize < numBytes || fileSize > MaxFileSize) return FALSE;
    int oldSectors = SectorCount();
    int newSectors = divRoundUp(fileSize, SectorSize);
    int indexNeeded = (newSectors > NumDirect && indirectSector == -1) ? 1 : 0;
    // 先检查空间，失败时不改位图、长度和原扇区。
    if (newSectors > oldSectors &&
        (freeMap == NULL || freeMap->NumClear() < newSectors - oldSectors + indexNeeded))
        return FALSE;
    if (newSectors == oldSectors) {
        numBytes = fileSize;
        return TRUE;
    }
    int index[NumIndirect];
    for (int i = 0; i < NumIndirect; i++) index[i] = -1;
    if (indirectSector != -1)
        synchDisk->ReadSector(indirectSector, (char *)index);
    char zero[SectorSize];
    memset(zero, 0, sizeof(zero));
    for (int i = oldSectors; i < newSectors; i++) {
        int sector;
        if (i < NumDirect) {
            sector = dataSectors[i] = freeMap->Find();
        } else {
            if (indirectSector == -1) indirectSector = freeMap->Find();
            sector = index[i - NumDirect] = freeMap->Find();
        }
        synchDisk->WriteSector(sector, zero);
    }
    if (indirectSector != -1)
        synchDisk->WriteSector(indirectSector, (char *)index);
    numBytes = fileSize;
    return TRUE;
}

//----------------------------------------------------------------------
// FileHeader::Deallocate
// 	De-allocate all the space allocated for data blocks for this file.
//
//	"freeMap" is the bit map of free disk sectors
//----------------------------------------------------------------------

void 
FileHeader::Deallocate(BitMap *freeMap)
{
    int numSectors = SectorCount();
    for (int i = 0; i < numSectors; i++) {
        int sector = ByteToSector(i * SectorSize);
	ASSERT(freeMap->Test(sector));  // ought to be marked!
	freeMap->Clear(sector);
    }
    if (indirectSector != -1) {
        ASSERT(freeMap->Test(indirectSector));
        freeMap->Clear(indirectSector);
    }
}

//----------------------------------------------------------------------
// FileHeader::FetchFrom
// 	Fetch contents of file header from disk. 
//
//	"sector" is the disk sector containing the file header
//----------------------------------------------------------------------

void
FileHeader::FetchFrom(int sector)
{
    synchDisk->ReadSector(sector, (char *)this);
}

//----------------------------------------------------------------------
// FileHeader::WriteBack
// 	Write the modified contents of the file header back to disk. 
//
//	"sector" is the disk sector to contain the file header
//----------------------------------------------------------------------

void
FileHeader::WriteBack(int sector)
{
    synchDisk->WriteSector(sector, (char *)this); 
}

//----------------------------------------------------------------------
// FileHeader::ByteToSector
// 	Return which disk sector is storing a particular byte within the file.
//      This is essentially a translation from a virtual address (the
//	offset in the file) to a physical address (the sector where the
//	data at the offset is stored).
//
//	"offset" is the location within the file of the byte in question
//----------------------------------------------------------------------

int
FileHeader::ByteToSector(int offset)
{
    ASSERT(offset >= 0 && offset < numBytes);
    int block = offset / SectorSize;
    if (block < NumDirect) return dataSectors[block];
    ASSERT(indirectSector != -1 && block - NumDirect < NumIndirect);
    int index[NumIndirect];
    synchDisk->ReadSector(indirectSector, (char *)index);
    return index[block - NumDirect];
}

//----------------------------------------------------------------------
// FileHeader::FileLength
// 	Return the number of bytes in the file.
//----------------------------------------------------------------------

int
FileHeader::FileLength()
{
    return numBytes;
}

//----------------------------------------------------------------------
// FileHeader::Print
// 	Print the contents of the file header, and the contents of all
//	the data blocks pointed to by the file header.
//----------------------------------------------------------------------

void
FileHeader::Print(bool showTime)
{
    int i, j, k;
    int numSectors = SectorCount();
    char *data = new char[SectorSize];

    printf("FileHeader contents.  File size: %d.", numBytes);
    if (showTime) {
        time_t stamp = modifiedTime;
        printf("  File modification time: %.24s.", ctime(&stamp));
    }
    printf("  File blocks:\n");
    for (i = 0; i < numSectors; i++) {
        if (i == NumDirect) printf(" Index2 (sector %d): ", indirectSector);
	printf("%d ", ByteToSector(i * SectorSize));
    }
    printf("\nFile contents:\n");
    for (i = k = 0; i < numSectors; i++) {
	synchDisk->ReadSector(ByteToSector(i * SectorSize), data);
        for (j = 0; (j < SectorSize) && (k < numBytes); j++, k++) {
	    if ('\040' <= data[j] && data[j] <= '\176')   // isprint(data[j])
		printf("%c", data[j]);
            else
		printf("\\%x", (unsigned char)data[j]);
	}
        printf("\n"); 
    }
    delete [] data;
}
