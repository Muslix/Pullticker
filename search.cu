// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
// IVF8192, 48-dimensional residual SQ8, five probes and five neighbours.
// Each block finds the top five for one query and one candidate list.
#include <cuda_runtime.h>
#include <cub/block/block_reduce.cuh>
#include <cfloat>
namespace {
constexpr int N=8192,D=48,K=5,B=256;
float *centers,*training,*queries,*distances;
int *offsets,*cells,*indices,*ids;
unsigned char *codes;

template<bool coarse>
__global__ void top(const float *q,const float *cent,const float *params,
                    const unsigned char *data,const int *bounds,const int *labels,
                    int *lists,int *out,float *dist) {
    using Pair=cub::KeyValuePair<int,float>;
    using Reduce=cub::BlockReduce<Pair,B>;
    __shared__ typename Reduce::TempStorage tmp;
    __shared__ float values[N];
    const int block=blockIdx.x, query=coarse?block:block/K, lane=threadIdx.x;
    const int cell=coarse?0:lists[block];
    const int base=coarse?0:bounds[cell], n=coarse?N:bounds[cell+1]-base;
    for(int i=lane;i<n;i+=B){
        float s=0;
        #pragma unroll 8
        for(int j=0;j<D;++j){
            float delta=q[query*D+j]-cent[j*N+(coarse?i:cell)];
            if(!coarse)delta-=params[j]+(data[base*D+j*n+i]+.5f)*(params[j+D]/255.f);
            s+=delta*delta;
        }
        values[i]=s;
    }
    __syncthreads();
    for(int k=0;k<K;k++){
        Pair best(-1,FLT_MAX);
        for(int i=lane;i<n;i+=B)if(values[i]<best.value)best=Pair(i,values[i]);
        Pair result=Reduce(tmp).Reduce(best,cub::ArgMin());
        if(!lane){
            if(coarse)lists[block*K+k]=result.key;
            else{
                out[block*K+k]=result.key<0?-1:labels[base+result.key];
                dist[block*K+k]=result.value;
            }
            if(result.key>=0)values[result.key]=FLT_MAX;
        }
        __syncthreads();
    }
}
}
#define CHECK(expr) do{auto error=(expr);if(error!=cudaSuccess)return cudaGetErrorString(error);}while(0)
#define ALLOC(buf,n) CHECK(cudaMalloc(&buf,(n)*sizeof(*buf)))
#define UP(buf,x,n) ALLOC(buf,n);CHECK(cudaMemcpy(buf,x,(n)*sizeof(*buf),cudaMemcpyHostToDevice))
extern "C" const char* upload(const float* c,const float* p,const int* b,
                             const int* l,const unsigned char* a){
    CHECK(cudaSetDeviceFlags(cudaDeviceScheduleBlockingSync));
    const int n=b[N];
    UP(centers,c,N*D);UP(training,p,2*D);UP(offsets,b,N+1);UP(indices,l,n);UP(codes,a,n*D);
    ALLOC(queries,370*D);ALLOC(cells,370*K);ALLOC(ids,370*K*K);ALLOC(distances,370*K*K);
    return nullptr;
}
extern "C" const char* search(int n,const float* x,int* out,float* d){
    if(n<1||n>370)return "invalid batch";
    CHECK(cudaMemcpy(queries,x,n*D*sizeof(float),cudaMemcpyHostToDevice));
    top<true><<<n,B>>>(queries,centers,training,codes,offsets,indices,cells,ids,distances);
    top<false><<<n*K,B>>>(queries,centers,training,codes,offsets,indices,cells,ids,distances);
    CHECK(cudaMemcpy(out,ids,n*K*K*sizeof(int),cudaMemcpyDeviceToHost));
    CHECK(cudaMemcpy(d,distances,n*K*K*sizeof(float),cudaMemcpyDeviceToHost));
    return nullptr;
}

// Verify every query descriptor against the shortlisted cards.
// Transposed reference matrices keep neighbouring reads coalesced.
namespace {
float *descriptors,*references;
int *starts,*winners;
__global__ void compare(const float* query,const float* ref,const int* offsets,int* result){
    using Pair=cub::KeyValuePair<int,float>;
    using Reduce=cub::BlockReduce<Pair,B>;
    __shared__ typename Reduce::TempStorage tmp;
    __shared__ float distance[512],q[128],best;
    __shared__ int winner;
    int row=blockIdx.x,card=blockIdx.y,t=threadIdx.x;
    int start=offsets[card],n=offsets[card+1]-start;
    if(t<128)q[t]=query[row*128+t];
    __syncthreads();
    for(int i=t;i<n;i+=B){
        float s=0;
        #pragma unroll 16
        for(int j=0;j<128;j++){
            float delta=q[j]-ref[start*128+n*j+i];
            s+=delta*delta;
        }
        distance[i]=s;
    }
    __syncthreads();
    for(int pass=0;pass<2;pass++){
        Pair local(-1,FLT_MAX);
        for(int i=t;i<n;i+=B)if(distance[i]<local.value)local=Pair(i,distance[i]);
        Pair pick=Reduce(tmp).Reduce(local,cub::ArgMin());
        if(t==0){
            if(!pass){
                winner=pick.key;best=pick.value;distance[winner]=FLT_MAX;
            }else result[card*gridDim.x+row]=(best<.82f*.82f*pick.value)?winner:-1;
        }
        __syncthreads();
    }
}
}
extern "C" const char* verify(const float* q,int n,const float* r,const int* boundaries,int k,int* out){
    if(n<=0||n>650||k<1||k>10||boundaries[0]!=0)return "unsupported shape";
    for(int i=0;i<k;i++)if(boundaries[i+1]-boundaries[i]<2||boundaries[i+1]-boundaries[i]>512)return "bad candidate size";
    if(!descriptors){
        ALLOC(descriptors,650*128);ALLOC(references,10*512*128);
        ALLOC(starts,11);ALLOC(winners,650*10);
    }
    CHECK(cudaMemcpy(descriptors,q,n*128*sizeof(float),cudaMemcpyHostToDevice));
    CHECK(cudaMemcpy(references,r,boundaries[k]*128*sizeof(float),cudaMemcpyHostToDevice));
    CHECK(cudaMemcpy(starts,boundaries,(k+1)*sizeof(int),cudaMemcpyHostToDevice));
    compare<<<dim3(n,k),B>>>(descriptors,references,starts,winners);
    CHECK(cudaMemcpy(out,winners,k*n*sizeof(int),cudaMemcpyDeviceToHost));
    return nullptr;
}
