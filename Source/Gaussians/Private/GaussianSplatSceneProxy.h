#pragma once

#include "GameplayTagContainer.h"
#include "GaussianSplatInterface.h"
#include "GaussianSplatVertexFactory.h"

#include "PrimitiveSceneProxy.h"
#include "SceneManagement.h"
#include "SceneView.h"
#include "MeshBatch.h"
#include "Materials/MaterialInterface.h"


class UGaussianSplatComponent;
class FGaussianSplatResource;
class FGaussianSplatResourceWrapper;
class FGSViewExtension;


class FGaussianSplatSceneProxy : public FPrimitiveSceneProxy, public IGaussianSplatInterface
{
public:
	FGaussianSplatSceneProxy(const UGaussianSplatComponent* InComponent);
	virtual ~FGaussianSplatSceneProxy();

	//~ Begin FPrimitiveSceneProxy Interface
	virtual void CreateRenderThreadResources(FRHICommandListBase& RHICmdList) override;
	virtual void DestroyRenderThreadResources() override;

	virtual SIZE_T GetTypeHash() const override;
	virtual uint32 GetMemoryFootprint() const override;

	virtual FPrimitiveViewRelevance GetViewRelevance(const FSceneView* View) const override;
	virtual void GetDynamicMeshElements(
		const TArray<const FSceneView*>& Views, 
		const FSceneViewFamily& ViewFamily, 
		uint32 VisibilityMap, 
		FMeshElementCollector& Collector) const override;
	//~ End FPrimitiveSceneProxy Interface

	//~ Begin IGaussianSplatInterface
	virtual FGaussianSplatResource* GetResource_RenderThread() const override;
	virtual inline FRHIUniformBuffer* GetProxyUniformBuffer() const override { return GetUniformBuffer(); }

	virtual inline const FBoxSphereBounds& GetSplatBounds() const override { return GetBounds(); };
	// athenea: the view's own lists too. The engine applies a scene capture's
	// show-only list and hidden components in its visibility pass, which the
	// splats' pass does not go through: every splat actor was drawn into every
	// capture, whatever the capture listed.
	virtual inline bool IsSplatShown(const FSceneView* InView) const override
	{
		if (!IsShown(InView))
		{
			return false;
		}
		if (InView == nullptr)
		{
			return true;
		}
		const FPrimitiveComponentId Id = GetPrimitiveComponentId();
		if (InView->HiddenPrimitives.Contains(Id))
		{
			return false;
		}
		return !InView->ShowOnlyPrimitives.IsSet() || InView->ShowOnlyPrimitives->Contains(Id);
	};

	virtual FRHIShaderResourceView* GetIndexBufferSRV() const override;
	virtual FRHIUnorderedAccessView* GetIndexBufferUAV() const override;

	virtual FRHIBuffer* GetIndexCountBuffer() const override;
	virtual FRHIShaderResourceView* GetIndexCountBufferSRV() const override;
	virtual FRHIUnorderedAccessView* GetIndexCountBufferUAV() const override;

	virtual bool RequiresNewCullingPass() const override;
	virtual FMatrix GetSplatLocalToWorld() const override { return GetLocalToWorld(); }
	virtual void MarkIndexBufferUpdated() override;

	virtual bool SupportsRelighting() const override;

	virtual inline float GetScaleMultiplier() const override { return ScaleMultiplier; }
	virtual inline const FVector4f* GetLightWeights() const override { return LightWeights; }
	virtual inline const FGSSplatEditParams& GetSplatEdit() const override { return SplatEdit; }
	virtual inline float GetSkinSeconds() const override { return SkinSeconds; }
	virtual inline uint32 GetMatteId() const override { return MatteId; }
	void SetSkinSeconds_RenderThread(float Seconds) { SkinSeconds = Seconds; }
	// athenea: the lamp groups' weights, set from the game thread by a render command.
	void SetLightWeights_RenderThread(const TArray<FVector4f>& Weights);
	virtual inline bool CastsSplatShadow() const override { return CastsDynamicShadow() || CastsStaticShadow(); }
	virtual bool HasAnyClippingTags(const FGameplayTagContainer& Tags, bool bExactMatch) const override;
	//~ End IGaussianSplatInterface

private:

	void CreateIndexBufferResources(FRHICommandListBase& RHICmdList);

private:
	// GPU Resources for the asset pointed to by the component
	// It is NOT safe to dereference this pointer on the game thread
	TSharedPtr<FGaussianSplatResourceWrapper> GaussianSplatResource_RenderThread;

	FBufferRHIRef IndexBuffer = nullptr;
	FShaderResourceViewRHIRef IndexBufferSRV = nullptr;
	FUnorderedAccessViewRHIRef IndexBufferUAV = nullptr;

	FBufferRHIRef IndexCountBuffer = nullptr;
	FShaderResourceViewRHIRef IndexCountBufferSRV = nullptr;
	FUnorderedAccessViewRHIRef IndexCountBufferUAV = nullptr;

	bool bRequiresIndexBufferUpdate = true;

	TWeakPtr<FGSViewExtension> ViewExtension;

	// Per-instance properties
	float ScaleMultiplier = 1.0f;
	FVector4f LightWeights[GSMaxLightLayers];
	FGSSplatEditParams SplatEdit;
	float SkinSeconds = 0.0f;
	uint32 MatteId = 0;

	FGameplayTagContainer ClippingTags;
	bool bClippingTagsExactMatchOnly = false;

	bool bDrawVFInMainPass = false;

	//Proxy vertex factory
	FGaussianSplatVertexFactory VertexFactory;
	FMaterialRenderProxy* ShadowMaterialProxy;
};
