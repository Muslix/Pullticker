// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
// Compiled by NVRTC for the active device on both Linux and Windows.
constexpr int N=8192,D=48,K=5,B=256;
constexpr float MAX_DIST=3.402823466e38f;

struct Pair {
    int key;
    float value;
    __device__ void take(int i, float d) {
        if(d<value || (d==value && i<key)) { key=i; value=d; }
    }
};

__device__ Pair warp_min(Pair p){
    for(int offset=16;offset;offset/=2){
        int i=__shfl_down_sync(0xffffffff,p.key,offset);
        float d=__shfl_down_sync(0xffffffff,p.value,offset);
        p.take(i,d);
    }
    return p;
}

// Only thread zero consumes the result. Callers synchronize after using it.
__device__ Pair block_min(Pair p){
    __shared__ Pair winners[B/32];
    int t=threadIdx.x;
    p=warp_min(p);
    if(!(t%32)) winners[t/32]=p;
    __syncthreads();
    if(t<32) p=warp_min(t<B/32?winners[t]:Pair{-1,MAX_DIST});
    return p;
}

// The starter index fits in memory. Reduce each tile of dot products to
// two neighbours per query, then merge the small result on the host.
extern "C" __global__ void nearest(const float *dots,const float *lengths,int n,
                                   int *ids,float *dist){
    int row=blockIdx.y,t=threadIdx.x,start=blockIdx.x*N;
    int out=2*(row*gridDim.x+blockIdx.x);
    Pair first{-1,MAX_DIST},second{-1,MAX_DIST};
    for(int i=start+t;i<n && i<start+N;i+=B){
        float d=lengths[i]-2.f*dots[row*n+i];
        if(d<first.value) { second=first; first={i,d}; }
        else second.take(i,d);
    }
    Pair pick=block_min(first);
    __shared__ int winner;
    if(!t){winner=ids[out]=pick.key;dist[out]=pick.value;}
    __syncthreads();
    pick=block_min(first.key==winner?second:first);
    if(!t){ids[out+1]=pick.key;dist[out+1]=pick.value;}
}

// IVF8192, 48-dimensional residual SQ8, five probes and five neighbours.
// Each block finds the top five for one query and one candidate list.
extern "C" __global__ void top(int coarse,const float *q,const float *cent,const float *params,
                    const unsigned char *data,const int *bounds,const int *labels,
                    int *lists,int *out,float *dist) {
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
        Pair best{-1,MAX_DIST};
        for(int i=lane;i<n;i+=B)best.take(i,values[i]);
        Pair result=block_min(best);
        if(!lane){
            if(coarse)lists[block*K+k]=result.key;
            else{
                out[block*K+k]=result.key<0?-1:labels[base+result.key];
                dist[block*K+k]=result.value;
            }
            if(result.key>=0)values[result.key]=MAX_DIST;
        }
        __syncthreads();
    }
}

// Verify every query descriptor against the shortlisted cards.
// Transposed reference matrices keep neighbouring reads coalesced.
extern "C" __global__ void compare(const float* query,const float* ref,const int* offsets,int* result){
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
        Pair local{-1,MAX_DIST};
        for(int i=t;i<n;i+=B)local.take(i,distance[i]);
        Pair pick=block_min(local);
        if(t==0){
            if(!pass){
                winner=pick.key;best=pick.value;distance[winner]=MAX_DIST;
            }else result[card*gridDim.x+row]=(best<.82f*.82f*pick.value)?winner:-1;
        }
        __syncthreads();
    }
}
