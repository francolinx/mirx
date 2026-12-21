module mirxdump

go 1.23

require github.com/dotabuff/manta v0.0.0

require (
	github.com/davecgh/go-spew v1.1.0 // indirect
	github.com/golang/protobuf v1.5.4 // indirect
	github.com/golang/snappy v0.0.3 // indirect
	google.golang.org/protobuf v1.36.11 // indirect
)

replace github.com/dotabuff/manta => ../../../runs/dota/tools/manta
